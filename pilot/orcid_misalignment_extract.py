"""Read-only census of same-paper ORCID misalignment indicators in remaining holds."""
import csv
import os
from pathlib import Path
import subprocess

from .active_hold_review import ROOT as HOLD
from .extract import HEADER, PROJECT, REGION, check, run
from .full_export import temporary_table
from .institution_extract import WORK
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .scope_reconciliation import save

ROOT = Path('reports/orcid-misalignment-01')
BASE = Path('reports/publish-active-holds-2014-2026-v1')
SQL = Path(__file__).with_name('orcid_misalignment_sql')


def main():
    os.umask(0o077)
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    publication = read(BASE/'release.json')['manifest']
    reviewed = read(HOLD/'review-reports.json')
    check(publication['state']=='validated' and publication['existing_assigned_holds']==reviewed['retained']['bylines']
          and publication['held_profiles']==reviewed['retained']['profiles'],'Hold cohort changed')
    (ROOT/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger = ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    session = (HOLD/'.session').read_text()
    session_file = ROOT/'.session'
    if session_file.exists():
        check(session_file.read_text()==session,'Hold review session changed')
    else:
        session_file.write_text(session)
    hold_inputs = read(HOLD/'inputs-after.json')
    names = next(ref for ref in hold_inputs if ref.endswith('_scale_raw_names'))
    affiliations = next(ref for ref in hold_inputs if ref.endswith('_scale_raw_affiliations'))
    prior = read(BASE/'cost-summary.json')['cumulative_estimated_usd']
    save(ROOT/'starting-cost.json',dict(cumulative_estimated_usd=prior))
    pins = {}
    for key in ('21decisions_temp','15current_evidence_temp'):
        table = temporary_table(read(HOLD/'results'/f'{key}.json')['job'])
        obj = show(table)
        pin = read(HOLD/'temporary-storage.json')['tables'][key]
        check(obj['location']==REGION and all(obj[k]==pin[k] for k in pin),'Hold evidence changed')
        pins[table] = {k:obj[k] for k in ('etag','schema','numRows','expirationTime')}
    for ref in (names,affiliations,WORK):
        obj = show(ref.replace('.',':',1))
        check(obj['location']==REGION and all(obj[k]==v for k,v in hold_inputs[ref].items()),'Source evidence changed')
    save(ROOT/'evidence-pins.json',pins)
    base = f"{PROJECT}.{publication['release_id']}"
    assignment = base+'.authorship_assignments'
    groups = base+'.group_profiles'
    assignment_pin = read(BASE/'output-schema.json')['authorship_assignments']
    assignment_metadata = show(assignment.replace('.',':',1))
    check(all(assignment_metadata.get(k)==value for k,value in assignment_pin.items()),
          'Published assignments changed')
    for template in sorted(SQL.glob('*.sql')):
        sql = (template.read_text().replace('__NAMES__',names).replace('__BASE__',base)
               .replace('__AFFILIATIONS__',affiliations).replace('__RAW__',WORK))
        path = write_sql(ROOT/'sql',template.stem,sql)
        if (ROOT/'results'/f'{path.stem}.json').exists():
            with ledger.open() as stream:
                check(any(row['purpose']==path.stem and row['status']=='done' and row['sha256']==digest(path)
                          for row in csv.DictReader(stream)),'Saved query differs from ledger')
        else:
            run(ROOT,prior,path,extra_reads=[names,affiliations,assignment,groups,WORK],analysis_limit=6,cumulative_limit=150,
                minimum_cap=192*2**20)
    counts = read(ROOT/'results/43misalignment_counts.json')
    check(sum(int(row['held_profiles']) for row in counts)==publication['held_profiles'],'Hold census lost profiles')
    after = show(assignment.replace('.',':',1))
    check(all(after.get(k)==value for k,value in assignment_pin.items()),
          'Published assignments changed during extraction')


if __name__=='__main__':
    main()
