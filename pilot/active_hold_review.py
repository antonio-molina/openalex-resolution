"""Reevaluate effective identity holds on a frozen release into a private draft."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import subprocess

from .extract import HEADER,PROJECT,RATE,REGION,TIB,check,run
from .full_export import temporary_table
from .institution_extract import IMPORTER,WORK
from .publish_2026 import digest,read,show
from .publish_replay import write_sql
from .provisional_seed_scale_udf import name_source
from .scope_reconciliation import save

ROOT=Path('reports/active-hold-review-01')
BASELINE=Path('reports/publish-seed-promotions-2014-2026-v1')
REPLAY=Path('reports/publish-replay-2014-2026-v1')
FOLLOWUP=Path('reports/provisional-corpus-02')
SCALE=Path('reports/provisional-seed-scale-01')
SQL=Path(__file__).with_name('active_hold_review_sql')


def extract(end):
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    release=read(BASELINE/'release.json')['manifest']
    check(release['state']=='validated' and digest(IMPORTER)==release['importer_sha256'],'Published importer scope changed')
    base=f"{PROJECT}.{release['release_id']}"
    replay=read(REPLAY/'release.json')['dataset'].replace(':','.',1)
    old={r['stage']:r for r in read(FOLLOWUP/'temporary-tables.json')}
    named=dict(inventory=old['13inventory_temp'],scope=old['11work_scope_temp'])
    refs={key:row['table'].replace(':','.',1) for key,row in named.items()}
    for key,table in (('related','related_profile_reviews'),('indexed_authors','doi_only_authorships')):
        refs[key]=f'{replay}.{table}'
    refs['names']=temporary_table(read(SCALE/'results/13raw_names_temp.json')['job']).replace(':','.',1)
    refs['affiliations']=temporary_table(read(SCALE/'results/14raw_affiliations_temp.json')['job']).replace(':','.',1)
    schemas=read(BASELINE/'output-schema.json')
    replay_schema=read(REPLAY/'output-schema.json')
    raw_metadata=read(SCALE/'inputs-after.json')[WORK]
    pin={WORK:raw_metadata,**{f'{base}.{name}':schemas[name] for name in
         ('authorship_assignments','group_profiles','work_versions','release_manifest','profile_redirects',
          'multiple_orcid_holds','case_profile_holds','profile_hold_events','doi_only_affiliation_holds')}}
    pin.update({refs[k]:replay_schema[refs[k].rsplit('.',1)[1]] for k in ('related','indexed_authors')})
    for key,row in named.items():
        pin[refs[key]]=dict(numRows=str(row['rows']),numBytes=str(row['bytes']),expirationTime=str(row['expiration_ms']))
    name_pin=read(SCALE/'temporary-storage.json')['tables']['13raw_names_temp']
    pin[refs['names']]={k:name_pin[k] for k in ('numRows','numBytes','expirationTime')}
    if 'affiliations' in refs:
        aff_pin=read(SCALE/'temporary-storage.json')['tables']['14raw_affiliations_temp']
        pin[refs['affiliations']]={k:aff_pin[k] for k in ('numRows','numBytes','expirationTime')}

    def fingerprint():
        def item(pair):
            ref,expected=pair
            obj=show(ref.replace('.',':',1))
            check(obj['location']==REGION and all(obj.get(k)==v for k,v in expected.items()),f'Pinned input changed: {ref}')
            return ref,{k:obj[k] for k in ('etag','schema','lastModifiedTime','expirationTime','view') if k in obj}
        with ThreadPoolExecutor(max_workers=5) as pool:
            return dict(pool.map(item,pin.items()))

    charges=BASELINE/'hold-reason-audit/publication-ledger.jsonl'
    earlier=sum(read_line['billed_bytes'] for line in charges.read_text().splitlines()
                if (read_line:=json.loads(line))['event']=='query_actual')*RATE/TIB
    prior=read(BASELINE/'cost-summary.json')['cumulative_estimated_usd']+earlier
    (ROOT/'results').mkdir(parents=True,mode=0o700,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    save(ROOT/'starting-cost.json',dict(cumulative_estimated_usd=prior,hold_count_audit_usd=earlier))
    before=fingerprint()
    initial=ROOT/'inputs-before.initial.json'
    if initial.exists():
        check(all(ref in before and before[ref]==obj for ref,obj in read(initial).items()),
              'The original evidence pins changed when adding review display evidence')
    save(ROOT/'inputs-before.json',before)
    stages=[('10start','SELECT 1 AS session_ready\n')]
    stages.extend((path.stem,path.read_text()) for path in sorted(SQL.glob('*.sql')) if int(path.stem[:2])<=end)
    if end>=31:
        overlay=(SQL.parent/'active_hold_review_draft_sql'/'authorship_assignments.sql').read_text()
        overlay=overlay.replace('`__RELEASES__`','hold_release_overlay')
        stages.append(('31full_overlay_audit', '''SELECT COUNT(*) AS positions,
 COUNTIF(profile_state='grouped') AS grouped,
 COUNTIF(profile_state='grouped_on_hold') AS grouped_on_hold,
 COUNTIF(profile_state='provisional') AS provisional,
 COUNTIF(reason_code IN ('release_retraction_index_only','release_compatible_name_variants')) AS released,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(explanation),'') IS NULL) AS invalid
FROM (
'''+overlay+')\n'))
    if end>=19:
        names=Path(__file__).with_name('active_hold_review_names.js').read_text()
        declaration=("CREATE TEMP FUNCTION hold_name_compatibility(payload ARRAY<STRING>) "
                     "RETURNS STRUCT<state STRING,a FLOAT64,b FLOAT64,operations ARRAY<STRING>> LANGUAGE js AS r")
        quotes="'"*3
        stages.append(('19hold_names_udf',declaration+quotes+'\n'+name_source()+'\n'+names+quotes+'\n'))
    for name,sql in sorted(stages):
        for key,value in (refs|dict(raw=WORK,base=base)).items():
            sql=sql.replace(f'__{key.upper()}__',value)
        path=write_sql(ROOT/'sql',name,sql)
        result=ROOT/'results'/f'{name}.json'
        if not result.exists():
            run(ROOT,prior,path,extra_reads=pin,analysis_limit=10,cumulative_limit=150,
                minimum_cap=192*2**20,allow_temp_function=True)
        else:
            with ledger.open() as stream:
                check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved query differs from its receipt')
        if name=='13cohort_audit':
            r={k:int(v) for k,v in read(result)[0].items()}
            check(r['profiles']==373345 and r['bylines']==release['existing_assigned_holds']
                  and r['indexed_profiles']==185 and not any(r[k] for k in ('mismatches','missing_index_links','other_reasons')),
                  'The active hold frame does not reconcile with the published release')
    if end>=90:
        check(fingerprint()==before,'Source or published releases changed')
        save(ROOT/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    extract(parser.parse_args().end)
