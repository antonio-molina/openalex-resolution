"""Reconcile and consolidate the three released slices in a private review session."""
import argparse
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, REGION, SOURCE, check, run
from .publish_2025 import cloud_snapshot, save
from .publish_2026 import read
from .sizes import collect

ROOT = Path('reports/profile-consolidation-2014-2026')
SQL = Path(__file__).with_name('profile_sql')
PUBLISHED = {2024:'publish-2014-2024-v1',2025:'publish-2025-v1',2026:'publish-2026-v1'}
ARCHIVES = {2024:'pilot-match-2014-2024',2025:'pilot-match-2025',2026:'pilot-full-2026'}
HOLD_TABLES = {2024:'anchor_review',2025:'anchor_review',2026:'multiple_orcid_holds'}


def result(root, stem):
    return read(root/'results'/f'{stem}.json')


def published(root=ROOT):
    return {y:read(root.parent/folder/'release.json')['manifest'] for y,folder in PUBLISHED.items()}


def snapshot(releases):
    return {str(y):cloud_snapshot(r['release_id'],('work_versions','release_manifest','authorship_assignments',
                                                  'proposed_author_groups',HOLD_TABLES[y]))
            for y,r in releases.items()}


def release_fingerprint(snapshots):
    """Compare release metadata independently of asynchronously populated storage metrics."""
    storage = {'numActivePhysicalBytes','numCurrentPhysicalBytes','numLongTermPhysicalBytes',
               'numTimeTravelPhysicalBytes','numTotalPhysicalBytes'}
    return {y:dict(dataset=r['dataset'],objects={
        name:{k:v for k,v in obj.items() if k not in storage}
        for name,obj in r['objects'].items()}) for y,r in snapshots.items()}


def verify_pins(root, expected):
    manifests = result(root,'02releases')
    source = next(t for t in result(root,'01metadata') if t['table_id']=='works_raw')
    check(len(manifests)==len(expected),'Missing published release')
    for row in manifests:
        y = int(row['slice_end'])
        pin = expected[y]
        check(all(str(pin[k])==str(row[k]) for k in ('release_id','state','source_modified_ms','works','authorships',
                                                     'archive_sha256'))
              and row['source_modified_ms']==source['last_modified_time']
              and row['state']=='validated','Published archive or source differs from the reviewed inputs')
    check(manifests[0]['pin_2025']==expected[2025]['archive_sha256']
          and manifests[0]['pin_2026']==manifests[1]['pin_2026']==expected[2026]['archive_sha256'],
          'Published lineage changed')


def verify_shards(root):
    grouped = {y:{} for y in PUBLISHED}
    for r in result(root,'12work_shards'):
        grouped[int(r['slice_end'])][r['shard']] = {k:int(v) for k,v in r.items() if k not in ('slice_end','shard')}
    for y,folder in PUBLISHED.items():
        check(grouped[y]==read(root.parent/folder/'expected-shards.json'),'Live packed bylines differ from the approved release')


def prepare(root, start, end):
    releases = published(root)
    prior = read(root.parent/PUBLISHED[2024]/'audit.json')['estimated_cumulative_with_first_month_usd']
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT,'Unexpected active configuration')
    cloud_snapshot(SOURCE,())
    (root/'results').mkdir(exist_ok=True,parents=True)
    before = root/'releases-before.json'
    if not before.exists():
        save(before,snapshot(releases))
    settings = root/'settings.json'
    config = dict(prior=prior,project=PROJECT,region=REGION,source=SOURCE,releases=releases)
    if settings.exists():
        check(read(settings)=={**config,'releases':{str(k):v for k,v in releases.items()}},'Run parameters changed')
    else:
        save(settings,config)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    for path in sorted(SQL.glob('[0-9][0-9]*.sql')):
        number = int(path.name[:2])
        if number>end:
            break
        if not (root/'results'/f'{path.stem}.json').exists():
            check(number>=start,f'Missing earlier stage {path.stem}')
            run(root,prior,path)
        if path.stem=='02releases':
            verify_pins(root,releases)
        elif path.stem=='12work_shards':
            verify_shards(root)
        elif path.stem=='14work_check':
            r = result(root,path.stem)[0]
            check(int(r['errors'])==0 and int(r['works'])==int(r['distinct_works'])
                  ==sum(v['works'] for v in releases.values())
                  and int(r['authorships'])==sum(v['authorships'] for v in releases.values()),
                  'Missing, overlapping or incorrect released works')
        elif path.stem in ('21profile_check','25hold_check'):
            check(all(not int(r['errors']) for r in result(root,path.stem)),'Profile or hold verification failed')
        elif path.stem in ('39metadata','39releases'):
            baseline = '01metadata' if path.stem=='39metadata' else '02releases'
            check(result(root,path.stem)==result(root,baseline),'Source or release manifest changed')
    if end>=39:
        after = snapshot(releases)
        save(root/'releases-after.json',after)
        check(release_fingerprint(after)==release_fingerprint(read(before)),'Release metadata changed')


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--start',type=int,default=1)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--sizes',action='store_true')
    args = parser.parse_args()
    if args.sizes:
        collect(args.root)
    else:
        prepare(args.root,args.start,args.end)
