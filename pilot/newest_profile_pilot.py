"""Read-only newest-first pilot of missed ORCID and contextual identity rules."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess

from . import post_correction as preceding
from .extract import HEADER,PROJECT,check,run
from .full_export import temporary_table
from .institution_extract import IMPORTER,WORK
from .publish_2026 import digest,read
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT=Path('reports/newest-profile-pilot-01')
BASE=Path('reports/publish-established-first-2014-2026-v1')
PREV=Path('reports/established-first-01')
SQL=Path(__file__).with_name('newest_profile_pilot_sql')


def inputs():
    release=read(BASE/'release.json')['manifest']
    check(release['state']=='validated' and release['importer_sha256']==digest(IMPORTER),'Importer or release differs')
    base=f"{PROJECT}.{release['release_id']}"
    _,old,old_pins=preceding.inputs()
    refs={key:old[key] for key in ('scope','names','affiliations')}
    pins={ref:old_pins[ref] for ref in refs.values()}
    for key,run_dir,stage in (('corpus',PREV,'12corpus_temp'),('options',PREV,'37attachment_options_temp'),
                              ('teams',preceding.ROOT,'25teams_temp')):
        ref=temporary_table(read(run_dir/'results'/f'{stage}.json')['job']).replace(':','.',1)
        refs[key]=ref
        expected=read(run_dir/'temporary-storage.json')['tables'][stage]
        pins[ref]={k:expected[k] for k in ('numRows','numBytes','expirationTime')}
    refs.update(base=base,raw=WORK)
    pins[WORK]=read(BASE/'inputs-after.json')[WORK]
    published=read(BASE/'output-schema.json')
    for name in ('profile_merge_routes','profile_redirects','group_profiles','case_profile_holds','multiple_orcid_holds',
                 'orcid_corrections','work_versions','release_manifest'):
        pins[f'{base}.{name}']=published[name]
    return release,refs,pins


def main(end):
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    release,refs,pins=inputs()
    before=preceding.fingerprint(pins)
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger=ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    save(ROOT/'budget-reset.json',dict(current_limit_usd=150,prior_for_new_budget_usd=0,
         previous_ledger_estimated_usd=read(Path('reports/provisional-next-plan-01/cost-summary.json'))['cumulative_estimated_usd']))
    save(ROOT/'inputs-before.json',before)
    manual=read(Path('reports/established-subsets-01/review-constraints.json'))
    refs['manual_refs']=json.dumps(sorted({row['kept_separate'] for row in manual}))
    stages={'10start':'SELECT 1 AS session_ready\n'}
    stages.update({p.stem:p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2])<=end})
    for stage, source in (
            ('21anchor_witnesses_temp','14witnesses_temp'), ('22anchor_cases','15cases'),
            ('23anchor_members_temp','16members_temp'), ('24anchor_evidence_temp','17evidence_temp'),
            ('25anchor_profiles','18profiles'),
    ):
        if int(stage[:2]) <= end:
            stages[stage]=(SQL/f'{source}.sql').read_text().replace('missed_pilot_', 'anchor_pilot_').replace(
                "'missed_orcid'", "'missed_orcid_with_anchor'")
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
            run(ROOT,0,path,extra_reads=pins,analysis_limit=12,cumulative_limit=150,
                minimum_cap=192*2**20)
    if end>=90:
        check(preceding.fingerprint(pins)==before,'A published input changed')
        save(ROOT/'inputs-after.json',before)


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--end',type=int,default=99)
    main(p.parse_args().end)
