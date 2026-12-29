"""Private, read-only full-corpus candidate inventory. No inference path."""
import argparse
import csv
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess

from .extract import HEADER, PROJECT, check, run
from .institution_extract import IMPORTER, RETRACTIONS, WORK, importer_where
from .publish_2026 import digest, read, show
from .publish_replay_payload import DEST
from .scope_reconciliation import save

SQL = Path(__file__).with_name('rules_only_sql')
REPORTS = Path('reports')
RELEASE = REPORTS/'publish-replay-2014-2026-v1'
PILOT = REPORTS/'automation-first-pilot-01'


def pin():
    sources = {}
    for ref, old in ((WORK, read(RELEASE/'inputs-after.json')['tables'][WORK]),
                     (RETRACTIONS, read(RELEASE/'inputs-after.json')['tables'][RETRACTIONS])):
        value = show(ref.replace('.',':',1))
        keys = ('tableReference','lastModifiedTime','etag','numRows','schema')
        sources[ref] = {k:value.get(k) for k in keys}
        check(sources[ref] == {k:old.get(k) for k in keys}, f'Input changed: {ref}')
    consolidated = read(RELEASE/'anchors-after.json')
    datasets = {
        DEST: ('release_manifest','work_versions','group_profiles','doi_only_authorships'),
        'openalex_resolution_sept26_profiles_2014_2026_v1': ('group_profiles','multiple_orcid_holds','work_versions'),
        'openalex_resolution_sept26_institutions_2014_2026_v1': ('profile_institutions',),
        **{f'openalex_resolution_sept26_{part}_v1': ('work_versions',) for part in ('2014_2024','2025','2026')},
    }
    requests = [(dataset,name,f"{PROJECT}:{dataset}.{name}")
                for dataset,objects in datasets.items() for name in objects]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for (dataset,name,ref), obj in zip(requests,pool.map(show,(r[2] for r in requests)),strict=True):
            keys = ('tableReference','lastModifiedTime','etag','numRows','view','type','location')
            sources[ref] = {k:obj.get(k) for k in keys}
            check(obj['location']=='europe-west2', f'Unexpected location: {ref}')
            if dataset in consolidated and name in consolidated[dataset]['objects']:
                old = consolidated[dataset]['objects'][name]
                check(sources[ref]=={k:old.get(k) for k in keys}, f'Approved release changed: {ref}')
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--end',type=int,default=99)
    args = parser.parse_args()
    os.umask(0o077)
    root = args.directory
    (root/'results').mkdir(mode=0o700,parents=True,exist_ok=True)
    folder = root/'rules_only_sql'
    folder.mkdir(exist_ok=True)
    ledger = root/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    release = read(RELEASE/'release.json')['manifest']
    check(digest(IMPORTER)==release['importer_sha256'], 'Importer file changed since published replay')
    check(subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()==PROJECT
          and subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip(), 'Unexpected Cloud configuration')
    before = pin()
    save(root/'inputs-before.json', before)
    prior = read(PILOT/'summary.json')['cumulative_estimated_usd']
    work = folder/'11work_scope_temp.sql'
    sql = (SQL/'work_scope.template').read_text().replace('__IMPORTER_WHERE__',importer_where(IMPORTER))
    if work.exists():
        check(work.read_text()==sql,'Pinned scope SQL changed')
    else:
        work.write_text(sql)
    pilot_cache = []
    for receipt in sorted((PILOT/'ai').glob('*.json')):
        cached = read(receipt)
        if cached['status']=='completed' and cached['model']=='gemini-3.1-flash-lite' and cached['region']=='eu':
            features = cached['request']['contents'][0]['parts'][0]['text']
            pilot_cache.append("'" + hashlib.sha256(features.encode()).hexdigest() + "'")
    pattern = (SQL/'request_patterns.template').read_text().replace('__PILOT_CACHE__', ','.join(pilot_cache) or "''")
    generated = [work]
    for name, text in [('33request_patterns_temp',pattern)] + [
        (f'{i:02}year_{year}', (SQL/'annual.template').read_text().replace('__YEAR__',str(year)))
        for i,year in enumerate(range(2026,2013,-1),40)
    ]:
        path = folder/f'{name}.sql'
        if path.exists():
            check(path.read_text()==text,f'Generated stage changed: {name}')
        else:
            path.write_text(text)
        generated.append(path)
    for path in sorted([*generated,*SQL.glob('[0-9][0-9]*.sql')], key=lambda p:p.name):
        if int(path.name[:2])>args.end:
            break
        receipt = root/'results'/f'{path.stem}.json'
        if not receipt.exists():
            run(root,prior,path)
        else:
            with ledger.open() as stream:
                finished = [row for row in csv.DictReader(stream)
                            if row['purpose']==path.stem and row['status']=='done']
            check(finished and finished[-1]['sha256']==digest(path),
                  f'Existing result has different SQL: {path.name}')
        if path.stem == '00release_manifest':
            actual = read(receipt)
            check(len(actual)==1 and all(str(actual[0][key])==str(expected)
                  for key,expected in release.items() if key!='validated_at'), 'Published replay marker changed')
        if path.stem in ('12work_check','14raw_check'):
            result = read(receipt)[0]
            check(int(result['works'])==int(result.get('distinct_works',release['works']))==release['works']
                  and int(result['positions'])==release['authorships'] and not int(result['errors']),
                  f'Release parity mismatch: {path.name}')
    if args.end>=99:
        check(pin()==before,'Pinned inputs changed during rules-only pass')
        save(root/'inputs-after.json',before)


if __name__=='__main__':
    main()
