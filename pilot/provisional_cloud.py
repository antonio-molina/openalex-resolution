"""Create a private temporary profile bootstrap and reconcile journal-priority versions."""
import argparse
import csv
import os
from pathlib import Path
import subprocess

from .extract import GIB, HEADER, PROJECT, RATE, REGION, TIB, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, RETRACTIONS, WORK, importer_where
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .scope_reconciliation import save

RELEASE = Path('reports/seed-affiliation-iteration-01/round-03/release')
ROOT = Path('reports/provisional-profiles-01')


def cloud(output=ROOT):
    root = output/'cloud'
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    (root/'sql').mkdir(exist_ok=True)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    manifest = read(RELEASE/'release.json')['manifest']
    check(manifest['state']=='validated' and digest(IMPORTER)==manifest['importer_sha256'],
          'Expected the validated source scope')
    base = f"{PROJECT}.{manifest['release_id']}"
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(),'Unexpected Cloud configuration')
    fields = ('tableReference','location','type','etag','lastModifiedTime','schema','view')
    names = ('work_versions','authorship_assignments','release_manifest')
    refs = (WORK, RETRACTIONS, *(f'{base}.{name}' for name in names))
    schema = read(RELEASE/'output-schema.json')
    raw_pin = read(RELEASE/'inputs-after.json')[WORK.replace('.',':',1)]

    def pins():
        result = {}
        targets = {WORK:raw_pin, **{f'{base}.{name}':schema[name] for name in names}}
        for ref in refs:
            obj = show(ref.replace('.',':',1))
            check(obj['location']==REGION and all(obj.get(k)==v for k,v in targets.get(ref,{}).items()),
                  f'Cloud input changed: {ref}')
            result[ref] = {k:obj[k] for k in fields if k in obj}
        return result

    before = pins()
    save(root/'inputs-before.json',before)
    prior = read(RELEASE/'cost-summary.json')['cumulative_estimated_usd']
    directory = Path(__file__).with_name('provisional_sql')
    stages = [('10start','SELECT 1 AS session_ready\n')]
    stages.extend((path.stem,path.read_text()) for path in sorted(directory.glob('*.sql')))
    version_selection=(directory/'13version_audit.sql').read_text().split('), prior AS (',1)[0]+')\n'
    for stage, sql in stages:
        sql=sql.replace('__VERSION_SELECTION__',version_selection)
        sql = sql.replace('__BASE__',base).replace('__WORK__',WORK).replace('__IMPORTER_WHERE__',importer_where(IMPORTER))
        path = write_sql(root/'sql',stage,sql)
        result = root/'results'/f'{stage}.json'
        if result.exists():
            with ledger.open() as stream:
                check(any(r['purpose']==stage and r['status']=='done' and r['sha256']==digest(path)
                          for r in csv.DictReader(stream)), 'Cached job receipt mismatch')
        else:
            run(root,prior,path,extra_reads=refs)
        if stage=='12bootstrap_audit':
            count = manifest['standalone_unresolved']+manifest['standalone_held']
            expected = dict(positions=count,profiles=count,lifted_holds=manifest['standalone_held'],invalid=0)
            check({k:int(v) for k,v in read(result)[0].items()}==expected,'Bootstrap counts do not match the release')
        if stage=='16new_profiles_audit':
            scope={r['status']:r for r in read(root/'results/13version_audit.json')}
            added=scope['newly_in_scope']
            actual={k:int(v) for k,v in read(result)[0].items()}
            check(actual['positions']==actual['profiles']==int(added['selected_bylines'])
                  and actual['works']==int(added['works']) and actual['invalid']==actual['work_count_mismatches']==0,
                  'New provisional positions do not reconcile to the selected raw versions')
    check(pins()==before,'Inputs changed during provisional profile bootstrap')
    save(root/'inputs-after.json',before)
    objects={}
    for stage in ('11bootstrap_temp','15new_profiles_temp'):
        table=temporary_table(read(root/'results'/f'{stage}.json')['job'])
        obj=show(table)
        seconds=(int(obj['expirationTime'])-int(obj['creationTime']))/1000
        objects[stage]=dict(table=table,rows=int(obj['numRows']),expiration_ms=int(obj['expirationTime']),
                            logical_bytes=int(obj['numBytes']),storage_upper_usd=int(obj['numBytes'])/GIB*seconds/(86400*30)*0.10)
    storage=sum(o['storage_upper_usd'] for o in objects.values())
    with ledger.open() as stream:
        receipts = list(csv.DictReader(stream))
    billed = sum(int(r['billed'] or 0) for r in receipts if r['status'] in {'done','error'})
    cost = billed*RATE/TIB+storage
    save(root/'summary.json',dict(tables=objects,rows=sum(o['rows'] for o in objects.values()),
          billed_bytes=billed,analysis_usd=billed*RATE/TIB,
          storage_upper_usd=storage,incremental_usd=cost,cumulative_usd=prior+cost,remaining_usd=300-prior-cost,
          vertex_ai_calls=0))


if __name__ == '__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT)
    cloud(parser.parse_args().out)
