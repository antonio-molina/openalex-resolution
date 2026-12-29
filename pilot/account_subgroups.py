"""Recheck the bounded ORCID accounts and pilot supported provisional subgroups."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess

from .account_index_scale import ROOT as PRIOR
from .extract import HEADER, PROJECT, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .newest_profile_pilot import inputs as prior_inputs
from .post_correction import fingerprint
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT=Path('reports/account-subgroups-01')
BASE=Path('reports/publish-account-index-2014-2026-v1')
SQL=Path(__file__).with_name('account_subgroups_sql')
SCALE_ROOT=Path('reports/account-subgroups-scale-01')
SCALE_BASE=Path('reports/publish-account-subgroups-2014-2026-v1')


def main(end,*,scale_bridges=False):
    root=SCALE_ROOT if scale_bridges else ROOT
    base_dir=SCALE_BASE if scale_bridges else BASE
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    release=read(base_dir/'release.json')['manifest']
    check(release['state']=='validated' and release['importer_sha256']==digest(IMPORTER),
          'Importer or release differs')
    _,old,all_pins=prior_inputs()
    refs={k:old[k] for k in ('scope','names','affiliations')}
    pins={ref:all_pins[ref] for ref in refs.values()}
    sources=[
        ('corpus',ROOT if scale_bridges else PRIOR,'11corpus_temp'),
        ('oldframe',PRIOR,'14frame_temp'),
        ('olddecisions',PRIOR,'26decisions_temp'),
    ]
    if scale_bridges:
        sources.append(('pilot_panel',ROOT,'13panel_temp'))
    for key,directory,stage in sources:
        storage=read(directory/'temporary-storage.json')['tables']
        ref=temporary_table(read(directory/'results'/f'{stage}.json')['job']).replace(':','.',1)
        refs[key]=ref
        pins[ref]={k:storage[stage][k] for k in ('numRows','numBytes','expirationTime')}
    refs.update(base=f"{PROJECT}.{release['release_id']}",raw=WORK)
    pins[WORK]=read(base_dir/'inputs-after.json')[WORK]
    schema=read(base_dir/'output-schema.json')
    for name in ('account_merge_routes','profile_redirects','group_profiles','case_profile_holds',
                 'multiple_orcid_holds','orcid_corrections','work_versions','release_manifest'):
        pins[f"{refs['base']}.{name}"]=schema[name]
    before=fingerprint(pins)
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'sql').mkdir(exist_ok=True)
    ledger=root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    prior=read(base_dir/'cost-summary.json')['cumulative_estimated_usd']
    save(root/'budget.json',dict(limit_usd=150,prior_usd=prior,pilot_scan_ceiling_usd=22,
                                source_release=release['release_id']))
    save(root/'inputs-before.json',before)
    manual=read(Path('reports/established-subsets-01/review-constraints.json'))
    refs['manual_refs']=json.dumps(sorted({row['kept_separate'] for row in manual}))
    stages={'10start':'SELECT 1 AS session_ready\n'}
    stages.update({p.stem:p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2])<=end})
    if scale_bridges and end>=13:
        stages['13panel_temp']=(SQL/'remaining_panel.template').read_text()
    if scale_bridges and end>=22:
        stages['22payload_temp']=stages['22payload_temp'].replace(
            'STRUCT(g.account,g.cohort,g.positions AS postings',
            "STRUCT(g.account,'bridge_pilot' AS cohort,g.positions AS postings")
    if end>=23 and (SQL/'cluster.js').exists():
        signature='CREATE TEMP FUNCTION subgroup_cluster(payload STRING) RETURNS STRING LANGUAGE js AS r'
        stages['23subgroup_udf']=signature+"'''\n"+name_source()+"\n"+(SQL/'cluster.js').read_text()+"\n'''\n"
    if end>=25 and (SQL/'score.template').exists():
        for shard in range(8):
            stages[f'25s{shard:02d}_temp']=(SQL/'score.template').read_text().replace('__SHARD__',str(shard))
    refs['score_union']=' UNION ALL '.join(f'SELECT * FROM subgroup_score_{i}' for i in range(8))
    for name,sql in sorted(stages.items()):
        for key,ref in refs.items():
            sql=sql.replace(f'__{key.upper()}__',ref)
        path=write_sql(root/'sql',name,sql)
        receipt=root/'results'/f'{name}.json'
        if receipt.exists():
            with ledger.open() as stream:
                check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved query differs from receipt')
        else:
            run(root,prior,path,extra_reads=pins,analysis_limit=22,cumulative_limit=150,
                minimum_cap=192*2**20,allow_temp_function=True)
        if name=='12corpus_audit':
            a={k:int(v) for k,v in read(receipt)[0].items()}
            held=release['existing_assigned_holds']
            check(a==dict(positions=release['authorships'],corrected=release['orcid_corrections'],correction_error=0,
                          held=held,grouped=release['established_bylines']-held,provisional=release['provisional_bylines'],
                          missing_reference=0),'New release occurrence counts differ')
        if name=='14panel_audit':
            panel={r['cohort']:int(r['accounts']) for r in read(receipt)}
            expected={'bridge_scale':15401} if scale_bridges else {'account_bound':10109,'bridge_pilot':160}
            check(panel==expected and all(int(r['accounts'])==int(r['distinct_accounts'])
                                          for r in read(receipt)),'The reviewed cohorts are incomplete')
        zero={'29route_audit':('invalid_route','invalid_state','protected_moves','invalid_proof'),
              '30membership_audit':('work_conflicts','doi_conflicts','account_conflicts'),
              '31overlay_audit':('protected_moves','correction_error','missing_reference'),
              '32account_coverage':('unexpected','internal_errors'),
              '38redirect_audit':('retiring_refs_already_historical','potential_cycle')}
        if name in zero:
            check(all(int(read(receipt)[0][k])==0 for k in zero[name]),f'{name} failed')
    if end>=90:
        check(fingerprint(pins)==before,'A published input changed')
        save(root/'inputs-after.json',before)
        storage_receipt(root)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--scale-bridges',action='store_true')
    args=parser.parse_args()
    main(args.end,scale_bridges=args.scale_bridges)
