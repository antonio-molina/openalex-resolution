"""Run the account index and provisional-first clustering against the published corpus."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess

from .account_index import ROOT as PILOT
from .extract import HEADER, PROJECT, check, run
from .newest_profile_pilot import inputs
from .post_correction import fingerprint
from .provisional_seed_scale_udf import name_source
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT=Path('reports/account-index-scale-01')
SQL=Path(__file__).with_name('account_index_scale_sql')


def main(end):
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),
          'Unexpected Cloud configuration')
    release,refs,pins=inputs()
    before=fingerprint(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    prior=read(PILOT/'summary.json')['costs']['estimated_cumulative_usd']
    save(ROOT/'budget.json',dict(limit_usd=150,prior_usd=prior,scan_ceiling_usd=62,
                                source_release=release['release_id']))
    save(ROOT/'inputs-before.json',before)
    manual=read(Path('reports/established-subsets-01/review-constraints.json'))
    refs['manual_refs']=json.dumps(sorted({row['kept_separate'] for row in manual}))
    stages={'10start':'SELECT 1 AS session_ready\n'}
    stages.update({p.stem:p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2])<=end})
    udf=SQL/'cluster.js'
    if end>=23 and udf.exists():
        signature='CREATE TEMP FUNCTION account_cluster(payload STRING) RETURNS STRING LANGUAGE js AS r'
        stages['23account_cluster_udf']=signature+"'''\n"+name_source()+"\n"+udf.read_text()+"\n'''\n"
    if end>=25:
        for shard in range(16):
            stages[f'25s{shard:02d}_temp']=(SQL/'score.template').read_text().replace('__SHARD__',str(shard))
    refs['score_union']=' UNION ALL '.join(f'SELECT * FROM indexed_score_{i}' for i in range(16))
    for name,sql in sorted(stages.items()):
        for key,ref in refs.items():
            sql=sql.replace(f'__{key.upper()}__',ref)
        path=write_sql(ROOT/'sql',name,sql)
        receipt=ROOT/'results'/f'{name}.json'
        if receipt.exists():
            with ledger.open() as stream:
                check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved query differs from receipt')
        else:
            run(ROOT,prior,path,extra_reads=pins,analysis_limit=62,cumulative_limit=150,
                minimum_cap=192*2**20,allow_temp_function=True)
        if name=='12corpus_audit':
            a={k:int(v) for k,v in read(receipt)[0].items()}
            held=release['existing_assigned_holds']
            check(a==dict(positions=release['authorships'],corrected=release['orcid_corrections'],
                          correction_error=0,held=held,grouped=release['established_bylines']-held,
                          provisional=release['provisional_bylines'],missing_reference=0),'Corpus differs from release')
        required_zero={
            '29route_audit':('invalid_route','invalid_state','protected_moves','invalid_proof'),
            '30membership_audit':('work_conflicts','doi_conflicts','account_conflicts'),
            '31overlay_audit':('protected_moves','correction_error','missing_reference'),
            '32account_coverage':('unexpected','internal_errors'),
            '38redirect_audit':('retiring_refs_already_historical','potential_cycle'),
        }
        if name in required_zero:
            audit=read(receipt)[0]
            check(all(int(audit[field])==0 for field in required_zero[name]),f'{name} failed')
    if end>=38:
        overlay=(SQL/'assignment_overlay.template').read_text().replace('__BASE__',refs['base']).replace('__ROUTES__','indexed_routes')
        write_sql(ROOT/'sql','draft_assignment_projection',overlay)
    if end>=90:
        check(fingerprint(pins)==before,'A published input changed')
        save(ROOT/'inputs-after.json',before)
        storage_receipt(ROOT)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end',type=int,default=99)
    main(parser.parse_args().end)
