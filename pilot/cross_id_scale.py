"""Corpus-wide deterministic cross-ID history draft from the pinned release."""
import argparse
import csv
import os
from pathlib import Path
import subprocess

from .cross_id_context_extract import affiliation_expression, previous_table, udf, unescape_udf
from .cross_id_history_extract import inputs as release_inputs
from .extract import HEADER, PROJECT, check, run
from .post_correction import fingerprint
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT = Path('reports/cross-id-scale-2014-2026-01')
PRIOR = Path('reports/cross-id-context-recheck-01')
SQL = Path(__file__).with_name('cross_id_scale_sql')
ANALYSIS_LIMIT = 90
PARTS = range(4)


def inputs():
    release, refs, pins = release_inputs()
    ref, pin = previous_table('11corpus_temp')
    refs['corpus'] = ref
    pins[ref] = pin
    return release, refs, pins


def statements(refs, end):
    stages = {'10start': 'SELECT 1 AS session_ready', '13decode_udf': unescape_udf(), '14affiliation_udf': udf()}
    stages.update({p.stem: p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2]) <= end})
    if '15affiliation_dictionary_temp' in stages:
        stages['15affiliation_dictionary_temp'] = stages['15affiliation_dictionary_temp'].replace(
            '__AFFILIATION_KEYS__', affiliation_expression('[raw]'))
    templates = {
        '21': ('keys', 'keys_temp'),
        '22': ('index', 'index_temp'),
        '23': ('hits', 'hits_temp'),
        '24': ('frame', 'frame_v2_temp'),
        '26': ('scope', 'scope_temp'),
        '28': ('evidence', 'evidence_temp'),
        '31a': ('roster', 'roster_temp'),
        '31b': ('strong_score', 'strong_score_temp'),
        '31c': ('score_requirement', 'score_requirement_temp'),
        '31d': ('weak_score', 'weak_score_temp'),
        '31e': ('score_parse', 'score_parse_temp'),
        '32': ('decision_pruned', 'decision_temp'),
        '62': ('recheck_pairs', 'recheck_pairs_temp'),
        '96a': ('completeness_target', 'completeness'),
    }
    for number, (template, suffix) in templates.items():
        if int(number[:2]) > end:
            continue
        form = (SQL / f'{template}.template').read_text()
        for part in PARTS:
            stage = f'{number}p{part}_{suffix}'
            text = form
            if template == 'hits' and not (ROOT / 'results' / f'{stage}.json').exists():
                # The single-pass plan emits a sentinel for overflow instead of rescanning the index.
                stage = f'{number}p{part}_compact_hits_temp'
                text = (SQL / 'hits_compact.template').read_text()
            start, stop = 4 * part, 4 * part + 3
            keys = ' UNION ALL '.join(f'SELECT * FROM xid_keys_{p} WHERE shard={part}' for p in PARTS)
            hits = ' UNION ALL '.join(f'SELECT * FROM xid_hits_{p} WHERE shard BETWEEN {start} AND {stop}' for p in PARTS)
            sql = text.replace('__PART__', str(part)).replace('__START__', str(start)).replace('__END__', str(stop))
            sql = sql.replace('__KEY_UNION__', keys).replace('__HIT_UNION__', hits)
            stages[stage] = sql
    for label in ('scope', 'evidence', 'scores', 'roster'):
        refs[label + '_union'] = ' UNION ALL '.join(f'SELECT * FROM xid_{label}_{p}' for p in PARTS)
    refs['decision_union'] = ' UNION ALL '.join(f'SELECT * FROM xid_decisions_{p}' for p in PARTS)
    refs['score_union'] = refs['scores_union']
    refs['requirement_union'] = ' UNION ALL '.join(f'SELECT * FROM xid_score_requirement_{p}' for p in PARTS)
    refs['weak_score_union'] = ' UNION ALL '.join(f'SELECT * FROM xid_weak_score_{p}' for p in PARTS)
    refs['recheck_union'] = ' UNION ALL '.join(f'SELECT * FROM xid_recheck_pairs_{p}' for p in PARTS)
    if end >= 69:
        final_sources = {
            '69final_proposals_temp': '39a_proposals_temp',
            '70final_collision_keys_temp': '40collision_keys_temp',
            '71final_draft_temp': '41draft_temp',
            '72final_summary': '42summary',
            '73final_integrity': '43integrity',
            '74final_year_summary': '44year_summary',
            '75final_review_cases_temp': '45a_review_cases_temp',
            '76final_review_profiles': '46review_profiles',
            '77final_review_positions_temp': '47review_positions_temp',
            '78final_review_cases': '48review_cases',
            '79final_review_headers_temp': '49review_headers_temp',
            '80final_review_evidence': '50review_evidence',
            '81final_exact_archive_temp': '53exact_archive_temp',
            '82final_exact_archive_audit': '54exact_archive_audit',
            '83final_transport_temp': '98transport_temp',
            '84final_transport_audit': '99transport_audit',
            '85final_witness_audit': '94witness_audit',
            '86final_pilot_overlap': '95pilot_overlap',
        }
        logical = ('proposals','collision_keys','draft','review_cases','review_positions','review_headers',
                   'exact_archive','transport')
        corrected = ("SELECT initial.* FROM (__DECISION_UNION__) initial "
                     "LEFT JOIN xid_recheck_decisions revised USING(w,k) WHERE revised.w IS NULL "
                     "UNION ALL SELECT * FROM xid_recheck_decisions")
        for name, template in final_sources.items():
            if int(name[:2]) > end:
                continue
            sql = (SQL / f'{template}.sql').read_text().replace('__DECISION_UNION__', corrected)
            for table in logical:
                sql = sql.replace(f'xid_{table}',f'xid_final_{table}')
            stages[name] = sql
    if end >= 27:
        body = (SQL / 'history.js').read_text()
        stages['27a_history_udf'] = ("CREATE TEMP FUNCTION xhistory_prepare(records ARRAY<STRING>) "
                                    "RETURNS STRING LANGUAGE js AS r'''\n" + body + "'''")
    if end >= 30:
        body = name_source() + '\n' + (SQL / 'score.js').read_text()
        stages['30score_udf'] = ("CREATE TEMP FUNCTION xhistory_score(target STRING,history STRING) "
                                 "RETURNS STRING LANGUAGE js AS r'''\n" + body + "'''")
    if {'95pilot_overlap','86final_pilot_overlap'} & stages.keys():
        labels = {row['case_id'] for row in read(PRIOR/'independent-labels-extended.json')
                  if row['arm'] == 'proposal' and row['verdict'] == 'verified_match'}
        rows = [row for row in read(PRIOR/'decisions.json') if row['action'] == 'propose_attachment']
        check(all(len(row['profile_ref']) == 64 and
                  all(c in '0123456789ABCDEFabcdef' for c in row['profile_ref']) for row in rows),
              'Unexpected reference in frozen pilot')
        refs['pilot_proposals'] = ',\n'.join(
            f"STRUCT({int(row['byline']['work_id'].split('/W')[-1])} AS w,"
            f"{int(row['byline']['author_offset'])} AS k,'{row['profile_ref']}' AS profile_ref,"
            f"{str(row['case_id'] in labels).upper()} AS verified)" for row in rows)
    for name, sql in sorted(stages.items()):
        if int(name[:2]) > end:
            break
        for key, ref in refs.items():
            sql = sql.replace(f'__{key.upper()}__', ref)
        yield name, sql


def audit(name, data, release):
    if name == '11inventory':
        counts = {k: int(v) for k, v in data[0].items()}
        held = release['existing_assigned_holds']
        check(counts['positions'] == release['authorships'] and counts['held'] == held
              and counts['grouped'] == release['established_bylines'] - held
              and counts['provisional'] == release['provisional_bylines']
              and counts['pending_missing'] + counts['pending_with_account'] + counts['provisional_explicit_hold']
              == counts['provisional']
              and counts['corrected'] == release['orcid_corrections'] and not counts['correction_error'],
              'Current assignment reconstruction differs from its manifest')


def main(end, start=0):
    check(subprocess.check_output(['gcloud', 'config', 'get-value', 'project'], text=True).strip() == PROJECT
          and subprocess.check_output(['gcloud', 'auth', 'list', '--filter=status:ACTIVE',
                                       '--format=value(account)'], text=True).strip(), 'Unexpected Cloud configuration')
    release, refs, pins = inputs()
    before = fingerprint(pins)
    (ROOT / 'results').mkdir(mode=0o700, parents=True, exist_ok=True)
    (ROOT / 'sql').mkdir(exist_ok=True)
    save(ROOT / 'inputs-before.json', before)
    save(ROOT / 'baseline-manifest.json', release)
    prior = read(PRIOR / 'cost-summary.json')['cumulative_estimated_usd']
    save(ROOT / 'budget.json', dict(limit_usd=150, prior_usd=prior, analysis_limit_usd=ANALYSIS_LIMIT,
                                    release=release['release_id']))
    ledger = ROOT / 'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER + '\n')
    for name, sql in statements(refs, end):
        if int(name[:2]) < start:
            continue
        path = write_sql(ROOT / 'sql', name, sql)
        receipt = ROOT / 'results' / f'{name}.json'
        if receipt.exists():
            with ledger.open() as stream:
                check(any(r['purpose'] == name and r['status'] == 'done' and r['sha256'] == digest(path)
                          for r in csv.DictReader(stream)), 'Saved result differs from the query')
        else:
            run(ROOT, prior, path, extra_reads=pins, analysis_limit=ANALYSIS_LIMIT, cumulative_limit=150,
                minimum_cap=192 * 2**20, allow_temp_function=True)
        if name == '11inventory':
            audit(name, read(receipt), release)
    if end >= 90:
        check(fingerprint(pins) == before, 'An input changed during extraction')
        save(ROOT / 'inputs-after.json', before)
        storage_receipt(ROOT)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--end', type=int, default=99)
    options = parser.parse_args()
    main(options.end, options.start)
