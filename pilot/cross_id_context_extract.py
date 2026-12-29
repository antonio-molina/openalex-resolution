"""Recheck the prior name-bound cohort using contextual postings before the cap."""
import argparse
import csv
from html.entities import html5
from itertools import groupby
import json
import os
from pathlib import Path
import subprocess
from unicodedata import category, normalize

from .cross_id_history_extract import ROOT as PRIOR, SQL as PRIOR_SQL, inputs as pinned_release
from .extract import HEADER, PROJECT, check, run
from .full_export import temporary_table
from .missing_orcid_history import GENERIC_INSTITUTION_WORDS
from .post_correction import fingerprint
from .provisional_seed_pilot import INSTITUTION_WORDS, STOP
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT = Path('reports/cross-id-context-recheck-01')
SQL = Path(__file__).with_name('cross_id_context_sql')
LIMIT = 22
COHORT_SIZE = 306
COHORTS = {'random_missing', 'name_enriched_missing'}


def previous_table(stage):
    ref = temporary_table(read(PRIOR / 'results' / f'{stage}.json')['job']).replace(':', '.', 1)
    storage = read(PRIOR / 'temporary-storage.json')['tables'][stage]
    return ref, {k: storage[k] for k in ('numRows', 'numBytes', 'expirationTime')}


def inputs():
    release, refs, pins = pinned_release()
    for key, stage in (('corpus', '11corpus_temp'), ('frame', '13frame_temp'), ('block_map', '16block_map_temp')):
        ref, pin = previous_table(stage)
        refs[key] = ref
        pins[ref] = pin
    panel = [r for r in read(PRIOR / 'results/19target_gate.json')
             if r['gate'] == 'name_frame_bound' and r['cohort'] in COHORTS]
    check(len(panel) == COHORT_SIZE and len({(r['w'], r['k']) for r in panel}) == len(panel),
          'The baseline name-bound panel changed')
    refs['targets'] = ',\n'.join(f"STRUCT({int(r['w'])} AS w, {int(r['k'])} AS k)" for r in panel)
    return release, refs, pins, panel


def definition(name, source, argument='ARRAY<STRING>'):
    return (f"CREATE TEMP FUNCTION {name}(affiliations {argument})\n"
            "RETURNS ARRAY<STRING> LANGUAGE js AS r'''\n" + source + "'''")


def unescape_udf():
    source = (SQL / 'unescape.js').read_text()
    entities = {k: v for k, v in html5.items()
                if any(c.isalnum() or c in ',;\n&' for c in normalize('NFKC', v))}
    separators = '|'.join(sorted(html5.keys() - entities.keys()))
    source = source.replace('__ENTITIES__', json.dumps(entities, ensure_ascii=False, separators=(',', ':')))
    source = source.replace('__ENTITY_SEPARATORS__', json.dumps(separators))
    return definition('contextual_unescape', source)


def udf():
    source = (SQL / 'affiliation.js').read_text()
    for key, words in (('markers', INSTITUTION_WORDS), ('stop', STOP), ('generic', GENERIC_INSTITUTION_WORDS)):
        source = source.replace(f'__{key.upper()}__', json.dumps(sorted(words)))
    previous = {key: -1 for key in 'LN'}
    encoded = {key: [] for key in previous}
    for kind, group in groupby(range(0x110000), key=lambda point: category(chr(point))[0]):
        if kind not in encoded:
            continue
        start = next(group)
        end = start + sum(1 for _ in group)
        encoded[kind].append(f'{start - previous[kind] - 1:x}:{end - start:x}')
        previous[kind] = end
    for key, kind in (('LETTER', 'L'), ('NUMBER', 'N')):
        source = source.replace(f'__{key}_RANGES__', json.dumps(','.join(encoded[kind])))
    return definition('contextual_affiliations_v3', source, 'ARRAY<STRUCT<raw STRING, components ARRAY<STRING>>>')


def affiliation_expression(value):
    return rf"""contextual_affiliations_v3(ARRAY(
 SELECT AS STRUCT NORMALIZE_AND_CASEFOLD(REPLACE(redacted,'[email redacted]',''),NFKC) AS raw,
  ARRAY(SELECT REGEXP_REPLACE(NORMALIZE(NORMALIZE_AND_CASEFOLD(NORMALIZE(part,NFKC),NFD),NFD),r'\p{{M}}','')
        FROM UNNEST(SPLIT(REPLACE(REPLACE(redacted,CHR(59),','),CHR(10),','),',')) part) AS components
 FROM (SELECT REGEXP_REPLACE(text,r'[\p{{L}}\p{{N}}_.+-]+@[\p{{L}}\p{{N}}_.-]+','[email redacted]') AS redacted
       FROM UNNEST(contextual_unescape(IFNULL({value},[]))) text)))"""


def queries(refs):
    stages = {
        '10start': 'SELECT 1 AS session_ready',
        '13b_html_udf': unescape_udf(),
        '13e_affiliation_udf': udf(),
        '14ab_function_check': ('SELECT ' + affiliation_expression(
            "[CONCAT('Universit&eacute',CHR(59),' de Montr&eacute',CHR(59),'al'), "
            "'Dept of Chemistry, University of Oxford']") + ' AS signatures'),
    }
    stages.update({p.stem: p.read_text() for p in SQL.glob('*.sql')})
    stages['14b_target_context_temp'] = stages['14b_target_context_temp'].replace(
        '__AFFILIATION_KEYS__', affiliation_expression('a.affiliations[SAFE_OFFSET(t.k)].raw'))
    stages['16affiliation_keys_temp'] = stages['16affiliation_keys_temp'].replace(
        '__AFFILIATION_KEYS__', affiliation_expression('a.affiliations[SAFE_OFFSET(p.k)].raw'))
    for name in ('18candidate_sizes_temp', '19target_gate', '20positions_temp', '21a_works_temp',
                 '21c_seeds_temp', '22evidence_temp', '23redirect_audit'):
        sql = (PRIOR_SQL / f'{name}.sql').read_text().replace('xhist_', 'xctx_')
        sql = sql.replace('xctx_corpus', '`__CORPUS__`').replace('xctx_frame', 'xctx_target_tokens')
        if name == '19target_gate':
            sql = sql.replace("'name_frame_bound'", "'context_frame_bound'")
        name = {'20positions_temp': '20a_positions_temp', '23redirect_audit': '23a_redirect_audit'}.get(name, name)
        stages[name] = sql
    for name, sql in sorted(stages.items()):
        for key, ref in refs.items():
            sql = sql.replace(f'__{key.upper()}__', ref)
        yield name, sql


def audit(name, data, panel):
    if name == '19target_gate':
        source = {(r['w'], r['k']): (r['ts'], r['source_ref'], r['cohort']) for r in panel}
        current = {(r['w'], r['k']): (r['ts'], r['source_ref'], r['cohort']) for r in data}
        check(len(data) == COHORT_SIZE and current == source, 'Panel, versions or terminal references changed')
    if name == '23a_redirect_audit':
        values = {k: int(v) for k, v in data[0].items()}
        check(values['retired_references'] == 0 and values['positions'] == values['evidence_rows']
              and values['panel_size'] == COHORT_SIZE, 'Evidence scope or terminal reference audit failed')


def main(end):
    check(subprocess.check_output(['gcloud', 'config', 'get-value', 'project'], text=True).strip() == PROJECT
          and subprocess.check_output(['gcloud', 'auth', 'list', '--filter=status:ACTIVE',
                                       '--format=value(account)'], text=True).strip(), 'Unexpected Cloud configuration')
    release, refs, pins, panel = inputs()
    before = fingerprint(pins)
    (ROOT / 'results').mkdir(mode=0o700, parents=True, exist_ok=True)
    (ROOT / 'sql').mkdir(exist_ok=True)
    save(ROOT / 'inputs-before.json', before)
    save(ROOT / 'baseline-panel.json', panel)
    prior = read(PRIOR / 'cost-summary.json')['cumulative_estimated_usd']
    save(ROOT / 'budget.json', dict(limit_usd=150, prior_usd=prior, analysis_limit_usd=LIMIT,
                                    release=release['release_id']))
    ledger = ROOT / 'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER + '\n')
    for name, sql in queries(refs):
        if int(name[:2]) > end:
            break
        path = write_sql(ROOT / 'sql', name, sql)
        receipt = ROOT / 'results' / f'{name}.json'
        if receipt.exists():
            with ledger.open() as stream:
                check(any(r['purpose'] == name and r['status'] == 'done' and r['sha256'] == digest(path)
                          for r in csv.DictReader(stream)), 'Saved result differs from the query')
        else:
            run(ROOT, prior, path, extra_reads=pins, analysis_limit=LIMIT, cumulative_limit=150,
                minimum_cap=192 * 2**20, allow_temp_function=True)
        if name in ('19target_gate', '23a_redirect_audit'):
            audit(name, read(receipt), panel)
        if name == '14ab_function_check':
            check({'component:universite de montreal', 'component:university of oxford'}
                  <= set(read(receipt)[0]['signatures']), 'Affiliation normalization smoke test failed')
    if end >= 24:
        check(fingerprint(pins) == before, 'An input changed during extraction')
        save(ROOT / 'inputs-after.json', before)
        storage_receipt(ROOT)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end', type=int, default=24)
    main(parser.parse_args().end)
