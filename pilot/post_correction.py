"""Rules-only draft on selected work versions and corrected effective ORCIDs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import subprocess

from .active_hold_review import ROOT as HOLD
from .extract import HEADER, PROJECT, REGION, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .provisional_seed_scale import ROOT as SEED_SCALE
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT = Path('reports/post-correction-rules-01')
BASE = Path('reports/publish-orcid-misalignment-2014-2026-v1')
SQL = Path(__file__).with_name('post_correction_sql')
FOLLOWUP = Path('reports/provisional-corpus-02')
BUDGET = 150


def inputs():
    release = read(BASE/'release.json')['manifest']
    check(release['state']=='validated' and release['importer_sha256']==digest(IMPORTER),'Importer or release changed')
    base = f"{PROJECT}.{release['release_id']}"
    expected = read(BASE/'output-schema.json')
    pins = {f'{base}.{name}':expected[name] for name in ('authorship_assignments','group_profiles','author_profiles',
            'profile_redirects','multiple_orcid_holds','case_profile_holds','profile_hold_events','orcid_corrections',
            'orcid_hold_releases','work_versions','release_manifest','doi_only_affiliation_holds')}
    pins[WORK] = read(BASE/'inputs-after.json')[WORK]
    refs = dict(base=base,raw=WORK)
    early = {row['stage']:row for row in read(FOLLOWUP/'temporary-tables.json')}
    for key,stage in (('inventory','13inventory_temp'),('scope','11work_scope_temp')):
        item = early[stage]
        ref = item['table'].replace(':','.',1)
        refs[key] = ref
        pins[ref] = dict(numRows=str(item['rows']),numBytes=str(item['bytes']),expirationTime=str(item['expiration_ms']))
    for key,stage in (('names','13raw_names_temp'),('affiliations','14raw_affiliations_temp'),('rare_names','15rare_names_temp')):
        results = SEED_SCALE/'results'/f'{stage}.json'
        if not results.exists():
            continue
        ref = temporary_table(read(results)['job']).replace(':','.',1)
        refs[key] = ref
        t = read(SEED_SCALE/'temporary-storage.json')['tables'][stage]
        pins[ref] = {k:t[k] for k in ('numRows','numBytes','expirationTime')}
    for key,stage in (('hold_history','15current_evidence_temp'),('hold_decisions','21decisions_temp'),
                      ('hold_indexed','16indexed_evidence_temp')):
        ref = temporary_table(read(HOLD/'results'/f'{stage}.json')['job']).replace(':','.',1)
        refs[key] = ref
        t = read(HOLD/'temporary-storage.json')['tables'][stage]
        pins[ref] = {k:t[k] for k in ('numRows','numBytes','expirationTime')}
    return release,refs,pins


def fingerprint(pins):
    def inspect(pair):
        ref,want = pair
        obj = show(ref.replace('.',':',1))
        check(obj['location']==REGION and all(obj.get(k)==v for k,v in want.items()),f'Pinned input changed: {ref}')
        return ref,{key:obj[key] for key in ('etag','schema','lastModifiedTime','expirationTime','view') if key in obj}
    with ThreadPoolExecutor(max_workers=7) as pool:
        return dict(pool.map(inspect,pins.items()))


def main(end):
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    release,refs,pins = inputs()
    before = fingerprint(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger = ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    prior = read(BASE/'cost-summary.json')['cumulative_estimated_usd']
    save(ROOT/'starting-cost.json',dict(cumulative_estimated_usd=prior))
    save(ROOT/'inputs-before.json',before)
    manual = read(Path('reports/established-subsets-01/review-constraints.json'))
    refs['manual_refs'] = json.dumps(sorted({row['kept_separate'] for row in manual}))
    refs['feature_edge_union'] = ' UNION ALL '.join(f'SELECT * FROM corrected_generic_edges_{i}' for i in range(8))
    refs['feature_bucket_union'] = ' UNION ALL '.join(f'SELECT positions,profiles FROM corrected_feature_buckets_{i}' for i in range(8))
    stages = {'10start':'SELECT 1 AS session_ready\n'}
    stages.update({p.stem:p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2])<=end})
    if end>=17:
        quotes = "'''"
        declaration = 'CREATE TEMP FUNCTION corrected_name_check(left_names ARRAY<STRING>,right_names ARRAY<STRING>,require_all BOOL) RETURNS STRING LANGUAGE js AS r'
        stages['17corrected_name_udf'] = (declaration+quotes+'\n'+name_source()+'\n'
                        +Path(__file__).with_name('post_correction_names.js').read_text()+quotes+'\n')
    if end>=28:
        for i in range(8):
            stages[f'27d{i}_feature_buckets_temp'] = (SQL/'buckets.template').read_text().replace('__SHARD__',str(i))
            stages[f'28a{i}_generic_edges_temp'] = (SQL/'generic_edges.template').read_text().replace('__SHARD__',str(i))
    if end>=37:
        for i in range(1,4):
            excluded_sql = 'SELECT ref FROM UNNEST(ARRAY<STRING>[]) ref' if i==1 else ' UNION ALL '.join(
                f'SELECT ref FROM corrected_cliques_{j} CROSS JOIN UNNEST(members) ref' for j in range(1,i))
            stages[f'37cliques_{i}_temp'] = ((SQL/'clique.template').read_text().replace('__ROUND_TABLE__',f'corrected_cliques_{i}')
                .replace('__PRIOR__',excluded_sql).replace('__ROUND_NUMBER__',str(i)))
    if end>=53:
        overlay = (SQL.parent/'post_correction_draft_sql'/'authorship_assignments.sql').read_text()
        overlay = overlay.replace('__ROUTES__','corrected_routes').replace('__HOLD_RELEASES__','corrected_hold_release_overlay')
        stages['53draft_positions_audit'] = '''SELECT COUNT(*) AS positions,
 COUNTIF(profile_state='grouped') AS grouped,COUNTIF(profile_state='grouped_on_hold') AS held,
 COUNTIF(profile_state='provisional') AS provisional,
 COUNTIF(reason_code IN ('same_effective_orcid','same_seed_affiliation_or_coauthor')) AS moved,
 COUNTIF(reason_code='release_after_effective_orcid_recheck') AS release_only,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(explanation),'') IS NULL OR
    STARTS_WITH(profile_ref,'scitility-provisional:') IS DISTINCT FROM (profile_state='provisional')) AS invalid
FROM (\n'''+overlay+')\n'
    for name,sql in sorted(stages.items()):
        for key,ref in refs.items():
            sql = sql.replace(f'__{key.upper()}__',ref)
        path = write_sql(ROOT/'sql',name,sql)
        existing = ROOT/'results'/f'{name}.json'
        if existing.exists():
            with ledger.open() as f:
                check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(f)),'Saved query differs from receipt')
        else:
            run(ROOT,prior,path,extra_reads=pins,analysis_limit=31,cumulative_limit=BUDGET,
                minimum_cap=256*2**20,allow_temp_function=True)
        if name=='13corpus_audit':
            outcome = {k:int(v) for k,v in read(existing)[0].items()}
            held = release['existing_assigned_holds']
            check(outcome==dict(positions=release['authorships'],corrected=release['orcid_corrections'],
                         correction_error=0,held=held,grouped=release['established_bylines']-held,
                         provisional=release['provisional_bylines'],missing_reference=0),'Effective corpus differs from release')
    if end>=90:
        check(fingerprint(pins)==before,'Source or published release changed')
        save(ROOT/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    main(parser.parse_args().end)
