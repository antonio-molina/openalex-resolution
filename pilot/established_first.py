"""Re-evaluate proven byline links against a new release, attaching to established profiles first."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess

from . import post_correction as preceding
from .extract import HEADER,PROJECT,REGION,check,run
from .full_export import temporary_table
from .institution_extract import IMPORTER,WORK
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest,read
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=Path('reports/established-first-01')
BASE=Path('reports/publish-post-correction-2014-2026-v1')
PREVIOUS=preceding.ROOT
SQL=Path(__file__).with_name('established_first_sql')
REUSED=('13corpus_audit','32profile_evidence_temp','32z_internal_profile_names_temp','33work_keys_temp',
        '34pair_screen_temp','35pair_decisions_temp','36pairs_audit','40clusters_temp','41routes_temp','42profile_totals_temp',
        '43merge_audit','44hold_release_overlay_temp','46redirects_audit','48review_positions_temp','49review_headers_temp',
        '50review_cases','51review_works','52review_profiles','54merged_membership_audit','55witness_audit','56internal_name_audit')
BUDGET=150


def inputs():
    release=read(BASE/'release.json')['manifest']
    check(release['state']=='validated' and release['reviewed_draft_sha256']==digest(PREVIOUS/'review-reports.json')
          and digest(IMPORTER)==release['importer_sha256'],'Published baseline or draft differs')
    base=f"{PROJECT}.{release['release_id']}"
    _,old,old_pins=preceding.inputs()
    refs={key:old[key] for key in ('scope','names','affiliations')}
    pins={ref:old_pins[ref] for ref in refs.values()}
    for key,stage in (('old_corpus','12corpus_temp'),('old_edges','31combined_edges_temp')):
        ref=temporary_table(read(PREVIOUS/'results'/f'{stage}.json')['job']).replace(':','.',1)
        refs[key]=ref
        expected=read(PREVIOUS/'temporary-storage.json')['tables'][stage]
        pins[ref]={k:expected[k] for k in ('numRows','numBytes','expirationTime')}
    refs.update(base=base,raw=WORK)
    pins[WORK]=read(BASE/'inputs-after.json')[WORK]
    published=read(BASE/'output-schema.json')
    for name in ('authorship_assignments','profile_merge_routes','hold_release_overlay','group_profiles','author_profiles',
                 'profile_redirects','multiple_orcid_holds','case_profile_holds','orcid_corrections','work_versions','release_manifest'):
        pins[f'{base}.{name}']=published[name]
    return release,refs,pins


def main(end):
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE','--format=value(account)'],text=True).strip(),
          'Unexpected Cloud configuration')
    release,refs,pins=inputs()
    before=preceding.fingerprint(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    prior=read(BASE/'cost-summary.json')['cumulative_estimated_usd']
    save(ROOT/'starting-cost.json',dict(cumulative_estimated_usd=prior))
    save(ROOT/'inputs-before.json',before)
    manual=read(Path('reports/established-subsets-01/review-constraints.json'))
    refs['manual_refs']=json.dumps(sorted({row['kept_separate'] for row in manual}))
    stages={'10start':'SELECT 1 AS session_ready\n'}
    for name in REUSED:
        if int(name[:2])<=end:
            stages[name]=(preceding.SQL/f'{name}.sql').read_text()
    stages.update({p.stem:p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2])<=end})
    if end>=17:
        quotes="'''"
        body=Path(__file__).with_name('post_correction_names.js').read_text()
        stages['17corrected_name_udf']=('CREATE TEMP FUNCTION corrected_name_check(left_names ARRAY<STRING>,right_names ARRAY<STRING>,require_all BOOL) RETURNS STRING LANGUAGE js AS r'
                                      +quotes+'\n'+name_source()+'\n'+body+quotes+'\n')
    if end>=39:
        for i in range(1,4):
            excluded=' UNION ALL '.join(['SELECT ref FROM first_attachment_clusters CROSS JOIN UNNEST(members) ref']+
                [f'SELECT ref FROM corrected_cliques_{j} CROSS JOIN UNNEST(members) ref' for j in range(1,i)])
            stages[f'39cliques_{i}_temp']=((preceding.SQL/'clique.template').read_text().replace('__ROUND_TABLE__',f'corrected_cliques_{i}')
                  .replace('__PRIOR__',excluded).replace('__ROUND_NUMBER__',str(i)))
        stages['40clusters_temp']=stages['40clusters_temp'].replace('SELECT * FROM corrected_cliques_1',
                    'SELECT * FROM first_attachment_clusters UNION ALL SELECT * FROM corrected_cliques_1',1)
    if end>=53:
        overlay=(preceding.SQL.parent/'post_correction_draft_sql'/'authorship_assignments.sql').read_text()
        overlay=overlay.replace('__ROUTES__','corrected_routes').replace('__HOLD_RELEASES__','corrected_hold_release_overlay')
        overlay=overlay.replace('END AS explanation)\n','END AS explanation),\n r.previous_ref IS NOT NULL AS changed_in_this_pass\n')
        check('AS changed_in_this_pass' in overlay,'Could not instrument the reviewed assignment projection')
        stages['53draft_positions_audit']='''SELECT COUNT(*) AS positions,
 COUNTIF(profile_state='grouped') AS grouped,COUNTIF(profile_state='grouped_on_hold') AS held,
 COUNTIF(profile_state='provisional') AS provisional,COUNTIF(changed_in_this_pass) AS moved,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(explanation),'') IS NULL OR
 STARTS_WITH(profile_ref,'scitility-provisional:') IS DISTINCT FROM (profile_state='provisional')) AS invalid
FROM (\n'''+overlay+')\n'
    for name,sql in sorted(stages.items()):
        for key,ref in refs.items():
            sql=sql.replace(f'__{key.upper()}__',ref)
        path=write_sql(ROOT/'sql',name,sql)
        existing=ROOT/'results'/f'{name}.json'
        if not existing.exists():
            run(ROOT,prior,path,extra_reads=pins,analysis_limit=12.5,cumulative_limit=BUDGET,
                minimum_cap=256*2**20,allow_temp_function=True)
        else:
            with ledger.open() as stream:
                check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved query differs from receipt')
        if name=='13corpus_audit':
            a={k:int(v) for k,v in read(existing)[0].items()}
            held=release['existing_assigned_holds']
            check(a==dict(positions=release['authorships'],corrected=release['orcid_corrections'],correction_error=0,
                          held=held,grouped=release['established_bylines']-held,provisional=release['provisional_bylines'],
                          missing_reference=0),'Latest corpus or effective ORCID values differ from the validated release')
    if end>=90:
        check(preceding.fingerprint(pins)==before,'A published input changed')
        save(ROOT/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    main(parser.parse_args().end)
