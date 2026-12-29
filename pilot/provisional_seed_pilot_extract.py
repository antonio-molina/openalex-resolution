"""Extract a stratified sample of complete provisional OpenAlex-ID blocks."""
import csv
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, REGION, check, run
from .institution_extract import IMPORTER, WORK
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT = Path('reports/provisional-seed-pilot-01')
BASELINE = Path('reports/publish-established-subsets-2014-2026-v1')
FOLLOWUP = Path('reports/provisional-corpus-02')
SQL = Path(__file__).with_name('provisional_seed_pilot_sql')


def extract():
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    release = read(BASELINE/'release.json')['manifest']
    check(release['state']=='validated' and digest(IMPORTER)==release['importer_sha256'],'Published importer scope changed')
    base = f"{PROJECT}.{release['release_id']}"
    old = {r['stage']:r for r in read(FOLLOWUP/'temporary-tables.json')}
    named = dict(inventory=old['13inventory_temp'],scope=old['11work_scope_temp'])
    refs = {key:row['table'].replace(':','.',1) for key,row in named.items()}
    check(named['inventory']['rows']==release['authorships'] and named['scope']['rows']==release['works'],
          'The baseline inventories differ')
    baseline_schema = read(BASELINE/'output-schema.json')
    source = read(FOLLOWUP/'inputs-after.json')[WORK]
    pin = {WORK:source,**{f'{base}.{name}':baseline_schema[name] for name in
           ('multiple_orcid_holds','provisional_index','authorship_assignments','work_versions','release_manifest')}}
    for key,ref in refs.items():
        row = named[key]
        pin[ref] = dict(numRows=str(row['rows']),numBytes=str(row['bytes']),expirationTime=str(row['expiration_ms']))

    def fingerprint():
        result = {}
        for ref,expected in pin.items():
            obj = show(ref.replace('.',':',1))
            check(obj['location']==REGION and all(obj.get(k)==v for k,v in expected.items()),f'Pinned input changed: {ref}')
            result[ref] = {k:obj[k] for k in ('etag','schema','lastModifiedTime','expirationTime','view') if k in obj}
        return result

    (ROOT/'results').mkdir(parents=True,mode=0o700,exist_ok=True)
    (ROOT/'sql').mkdir(exist_ok=True)
    ledger = ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    before = fingerprint()
    prior = read(BASELINE/'cost-summary.json')['cumulative_estimated_usd']
    save(ROOT/'inputs-before.json',before)
    stages = [('10start','SELECT 1 AS session_ready\n')]
    stages.extend((path.stem,path.read_text()) for path in sorted(SQL.glob('*.sql')))
    for name,sql in stages:
        for key,value in refs.items()|dict(base=base,raw=WORK).items():
            sql = sql.replace(f'__{key.upper()}__',value)
        path = write_sql(ROOT/'sql',name,sql)
        result = ROOT/'results'/f'{name}.json'
        if not result.exists():
            run(ROOT,prior,path,extra_reads=pin,analysis_limit=8,cumulative_limit=150,minimum_cap=192*2**20)
        else:
            with ledger.open() as stream:
                check(any(r['purpose']==name and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)),'Saved query differs from its receipt')
        if name=='12frame_audit':
            check(sum(int(r['bylines']) for r in read(result))==release['provisional_bylines'],'Incomplete frame')
        if name=='22sample_audit':
            r={k:int(v) for k,v in read(result)[0].items()}
            check(r['positions']==r['expected']==r['distinct_positions'] and r['positions']<6000
                  and r['works']==r['name_works']==r['affiliation_works']==r['header_works']
                  and not r['missing_sizes'] and not r['offset_errors'],'Incomplete sample or source arrays')
        if name=='23export':
            check(len(read(result))==int(read(ROOT/'results/22sample_audit.json')[0]['positions']),'Export count mismatch')
    check(fingerprint()==before,'Source or published releases changed')
    save(ROOT/'inputs-after.json',before)
    storage_receipt(ROOT)


if __name__=='__main__':
    os.umask(0o077)
    extract()
