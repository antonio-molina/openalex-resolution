"""Match the complete 2014–2024 slice in one private, budgeted BigQuery session."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, REGION, SOURCE, bq, check, run
from .publish_2026 import show
from .sizes import collect

SQL = Path(__file__).with_name('history_sql')
ROOT = Path('reports/pilot-match-2014-2024')
RELEASES = {y:f'openalex_resolution_sept26_{y}_v1' for y in (2025,2026)}


def read(root, stage):
    return json.loads((root/'results'/f'{stage}.json').read_text())


def pins(root):
    releases = read(root,'02releases')
    source = next(t for t in read(root,'01metadata') if t['table_id']=='works_raw')
    check(len(releases)==2 and {r['release_id'] for r in releases}==set(RELEASES.values()),'Missing anchor release')
    for year,row in zip(sorted(RELEASES),releases,strict=True):
        expected = json.loads((Path(f'reports/publish-{year}-v1')/'release.json').read_text())['manifest']
        check(all(str(expected[k])==str(row[k]) for k in ('release_id','state','source_modified_ms','works',
                                                         'authorships','archive_sha256'))
              and row['state']=='validated' and row['source_modified_ms']==source['last_modified_time']
              and str(expected.get('proposed_groups',expected.get('proposed_2025_groups')))==row['new_groups']
              and str(expected.get('matched_2026_groups',0))==row['matched_groups'],
              'Published release differs from the reviewed snapshot')
    check(releases[0]['anchor_archive_sha256']==releases[1]['archive_sha256'],'Unlinked anchor releases')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--start',type=int,default=1)
    parser.add_argument('--end',type=int,default=99)
    parser.add_argument('--sizes',action='store_true')
    args = parser.parse_args()
    prior = json.loads(Path('reports/publish-2025-v1/audit.json').read_text())['estimated_cumulative_with_first_month_usd']
    if args.sizes:
        collect(ROOT)
        return
    active = subprocess.check_output(['gcloud','auth','list','--filter=status:ACTIVE',
                                       '--format=value(account)'],text=True).strip()
    configured = subprocess.check_output(['gcloud','config','get-value','project'],text=True).strip()
    check(active and configured==PROJECT,'Unexpected active configuration')
    for dataset in (SOURCE,*RELEASES.values()):
        metadata = show(f'{PROJECT}:{dataset}')
        check(metadata['location']==REGION and metadata['datasetReference']==dict(projectId=PROJECT,datasetId=dataset),
              'Unexpected Cloud dataset')
    (ROOT/'results').mkdir(exist_ok=True,parents=True)
    config = dict(prior=prior,project=PROJECT,region=REGION,source=SOURCE,releases=list(RELEASES.values()))
    settings = ROOT/'settings.json'
    if settings.exists():
        check(json.loads(settings.read_text())==config,'Run parameters changed')
    else:
        settings.write_text(json.dumps(config,indent=2))
    ledger = ROOT/'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER+'\n')
    for query in sorted(SQL.glob('[0-9][0-9]*.sql')):
        if int(query.name[:2])>args.end:
            break
        if not (ROOT/'results'/f'{query.stem}.json').exists():
            check(int(query.name[:2])>=args.start,f'Missing earlier stage {query.stem}')
            run(ROOT,prior,query)
        if query.stem=='02releases':
            pins(ROOT)
        if query.stem in ('39metadata','39releases'):
            baseline = '01metadata' if query.stem=='39metadata' else '02releases'
            check(read(ROOT,query.stem)==read(ROOT,baseline),'Cloud snapshot changed')
        if query.stem in ('20prior_reconciled','23version_check','24reviewed_anchors','28integrity','38export_check'):
            rows = read(ROOT,query.stem)
            check(rows and all(not int(row['errors']) for row in rows),f'Validation failed at {query.stem}')
        if query.stem=='20prior_reconciled':
            manifest = read(ROOT,'02releases')
            for year,row,release in zip(sorted(RELEASES),rows,manifest,strict=True):
                check(int(row['release_year'])==year and row['works']==release['works'] and row['positions']==release['authorships']
                      and row['new_groups']==release['new_groups'] and row['reused_groups']==release['matched_groups'],
                      'Published counts differ from the source-backed anchors')
        if query.stem=='24reviewed_anchors':
            a = rows[0]
            worksheet = Path('reports/publish-2026-v1/payload/multiple_orcid_holds.jsonl')
            held = [json.loads(line) for line in worksheet.read_text().splitlines()]
            endpoints = {(h['work_id'],h['source_updated_at'],h['author_offset']) for h in held}
            check(int(a['flagged_refs'])==83530 and int(a['multiple_orcid_cases'])==4
                  and int(a['held_endpoints'])==len(endpoints)
                  and int(a['held_rows'])==int(a['case_endpoints'])==len(held)==8,'Published hold scope changed')
        if query.stem=='35hold_summary':
            check(all(not int(r['wrongly_accepted']) for r in read(ROOT,query.stem)),'A flagged anchor accepted a match')



if __name__=='__main__':
    main()
