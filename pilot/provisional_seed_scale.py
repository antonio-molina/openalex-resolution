"""Run an unpublished corpus-wide provisional profile merge draft."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import subprocess

from .extract import HEADER,PROJECT,REGION,check,run
from .full_export import temporary_table
from .institution_extract import IMPORTER,WORK
from .provisional_seed_pilot_extract import BASELINE,FOLLOWUP,ROOT as PILOT
from .provisional_seed_scale_udf import udfs
from .publish_2026 import digest,read,show
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=Path('reports/provisional-seed-scale-01')
VALIDATION=Path('reports/provisional-seed-validation-01')
SQL=Path(__file__).with_name('provisional_seed_scale_sql')


def compare_pilot_block(row,expected):
    a={(m['old_ref'],m['survivor']) for m in row['redirects']}
    b={(m['previous_ref'].removeprefix('scitility-provisional:'),m['profile_ref'].removeprefix('scitility-provisional:'))
       for m in expected['moves']}
    actual_proof={(m['old_ref'],int(float(m['lw'])),int(float(m['lk'])),int(float(m['rw'])),int(float(m['rk'])))
                  for m in row['redirects']}
    reviewed_proof={(m['previous_ref'].removeprefix('scitility-provisional:'),
                     int(m['proof']['left']['work_id'].rsplit('/W',1)[1]),m['proof']['left']['author_offset'],
                     int(m['proof']['right']['work_id'].rsplit('/W',1)[1]),m['proof']['right']['author_offset'])
                    for m in expected['moves']}
    check(a==b and actual_proof==reviewed_proof and int(float(row['positions']))==expected['positions']
          and int(float(row['cluster_count']))==expected['groups']
          and int(float(row['participants']))==expected['participating_bylines']
          and int(float(row['moved']))==expected['moved_bylines']
          and int(float(row['profile_count']))==expected['profiles']
          and {r['reason']:int(float(r['n'])) for r in row['rejected']}==expected['declined_pairs'],
          f"Distributed scoring differs from the Python pilot on seed {expected['seed']}")


def extract(end):
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    release=read(BASELINE/'release.json')['manifest']
    check(release['state']=='validated' and digest(IMPORTER)==release['importer_sha256'],'Published importer scope changed')
    base=f"{PROJECT}.{release['release_id']}"
    old={r['stage']:r for r in read(FOLLOWUP/'temporary-tables.json')}
    named=dict(inventory=old['13inventory_temp'],scope=old['11work_scope_temp'])
    refs={key:row['table'].replace(':','.',1) for key,row in named.items()}
    check(named['inventory']['rows']==release['authorships'] and named['scope']['rows']==release['works'],
          'The baseline inventories differ')
    frame=temporary_table(read(PILOT/'results/11frame_temp.json')['job']).replace(':','.',1)
    refs['frame']=frame
    frame_meta=read(PILOT/'temporary-storage.json')['tables']['11frame_temp']
    baseline_schema=read(BASELINE/'output-schema.json')
    source=read(FOLLOWUP/'inputs-after.json')[WORK]
    pin={WORK:source,frame:{k:frame_meta[k] for k in ('numRows','numBytes','expirationTime')},
         **{f'{base}.{name}':baseline_schema[name] for name in
            ('multiple_orcid_holds','provisional_index','authorship_assignments','work_versions','release_manifest',
             'profile_redirects','group_profiles','case_profile_holds','profile_hold_events','doi_only_affiliation_holds')}}
    for key,row in named.items():
        pin[refs[key]]=dict(numRows=str(row['rows']),numBytes=str(row['bytes']),expirationTime=str(row['expiration_ms']))

    def fingerprint():
        def inspect(item):
            ref,expected=item
            obj=show(ref.replace('.',':',1))
            check(obj['location']==REGION and all(obj.get(k)==v for k,v in expected.items()),f'Pinned input changed: {ref}')
            return ref,{k:obj[k] for k in ('etag','schema','lastModifiedTime','expirationTime','view') if k in obj}
        with ThreadPoolExecutor(max_workers=5) as pool:
            return dict(pool.map(inspect,pin.items()))

    (ROOT/'results').mkdir(parents=True,mode=0o700,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    before=fingerprint()
    decision=read(VALIDATION/'review-reports.json')
    prior=decision['cost']['cumulative_estimated_usd']
    save(ROOT/'inputs-before.json',before)
    stages=[('10start','SELECT 1 AS session_ready\n')]
    stages.extend((path.stem,path.read_text()) for path in sorted(SQL.glob('*.sql')) if int(path.stem[:2])<=end)
    if end>=17:
        stages.extend((name,body) for name,body in udfs().items() if int(name[:2])<=end)
    if end>=45:
        overlay=(SQL.parent/'provisional_seed_scale_draft_sql'/'authorship_assignments.sql').read_text()
        for key,name in dict(delta='scale_delta',routes='scale_routes').items():
            overlay=overlay.replace(f'`__{key.upper()}__`',name)
        stages.append(('45bylines_audit', '''SELECT COUNT(*) AS positions,
 COUNTIF(profile_state='grouped') AS grouped,
 COUNTIF(profile_state='grouped_on_hold') AS grouped_on_hold,
 COUNTIF(profile_state='provisional') AS provisional,
 COUNTIF(reason_code='same_openalex_id_name_affiliation_or_distinctive_coauthor') AS promoted,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(explanation),'') IS NULL
  OR STARTS_WITH(profile_ref,'scitility-provisional:') IS DISTINCT FROM (profile_state='provisional')) AS invalid
FROM (
'''+overlay+')\n'))
    pilot=read(PILOT/'decisions.json') if end>=22 else []
    variables=refs|dict(base=base,raw=WORK,pilot_seeds=','.join(str(r['seed']) for r in pilot),
                        native_payload=(SQL/'native_payload.template').read_text().strip())
    for name,sql in sorted(stages):
        for key,value in variables.items():
            sql=sql.replace(f'__{key.upper()}__',value)
        path=write_sql(ROOT/'sql',name,sql)
        result=ROOT/'results'/f'{name}.json'
        if not result.exists():
            run(ROOT,prior,path,extra_reads=pin,analysis_limit=35,cumulative_limit=150,minimum_cap=256*2**20,allow_temp_function=True)
        else:
            with ledger.open() as stream:
                check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved query differs from its receipt')
        if name=='12core_audit':
            r={k:int(v) for k,v in read(result)[0].items()}
            original=read(PILOT/'score.json')
            check(r['positions']==original['eligible_frame_bylines'] and r['seeds']==original['eligible_frame_seeds']
                  and not r['invalid'],'The current merge frame does not reconcile to the pilot')
        if name=='22pilot_parity_native':
            observed={int(r['seed']):r for r in read(result)}
            check(set(observed)=={r['seed'] for r in pilot},'Pilot parity omitted a block')
            for expected in pilot:
                row=observed[expected['seed']]
                compare_pilot_block(row,expected)
        if name=='25score_audit':
            r=read(result)[0]
            original=read(PILOT/'score.json')
            check(int(r['positions'])==original['eligible_frame_bylines']
                  and int(r['seeds'])==original['eligible_frame_seeds'],'Scoring lost part of the frame')
    if end>=90:
        check(fingerprint()==before,'Source or published releases changed')
        save(ROOT/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    extract(parser.parse_args().end)
