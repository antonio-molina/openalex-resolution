"""Read-only comparison of exact importer eligibility against the consolidated release."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from .extract import PROJECT, REGION, SOURCE, check
from .institution_extract import IMPORTER, PROFILE_DATASET, RETRACTIONS, WORK, importer_where
from .publish_2026 import digest, query, read, show

PRIOR = 76.938568
SQL = Path(__file__).resolve().parents[1] / 'sql' / '03-scope'
PUBLISHED = Path('reports/publish-profiles-2014-2026-v1/release.json')
INSTITUTION_INPUTS = Path('reports/publish-institutions-2014-2026-v1/inputs-before.json')
INDEX_RELEASE_TIME = '2026-12-23 21:40:06+00'
TABLE_FIELDS = ('tableReference', 'type', 'etag', 'numRows', 'numBytes', 'lastModifiedTime', 'schema', 'view')


def save(path, data):
    if path.exists():
        check(read(path) == data, f'Pinned artifact changed: {path.name}')
    else:
        path.write_text(json.dumps(data, indent=2) + '\n')


def prepare(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    (root / 'results').mkdir(mode=0o700, exist_ok=True)
    (root / 'publication-ledger.jsonl').touch(exist_ok=True)
    predicate = importer_where(IMPORTER)
    template = SQL / 'reconcile.sql'
    sql = template.read_text()
    check(sql.count('__IMPORTER_WHERE__') == 1, 'Expected one exact importer WHERE substitution')
    resolved = root / 'reconcile.resolved.sql'
    expanded = sql.replace('__IMPORTER_WHERE__', predicate)
    if resolved.exists():
        check(resolved.read_text() == expanded, 'Resolved SQL changed')
    else:
        resolved.write_text(expanded)
    save(root / 'scope-receipt.json', dict(
        importer=str(IMPORTER.resolve()), importer_sha256=digest(IMPORTER), exact_resolved_where=predicate,
        template_sha256=digest(template), resolved_sql_sha256=digest(resolved),
        project_first_date='2014-01-01', project_last_date='2026-12-31',
        prior_cumulative_usd=PRIOR, job_cap_bytes=100 * 2**30, analysis_envelope_usd=8,
        budget_usd=300, planning_usd_per_tib=16))
    return resolved


def pin_metadata():
    dataset_names = (SOURCE, PROFILE_DATASET, RETRACTIONS.split('.')[1])
    datasets = {}
    for dataset in dataset_names:
        record = show(f'{PROJECT}:{dataset}')
        expected_ref = dict(projectId=PROJECT, datasetId=dataset)
        check(record['location'] == REGION and record['datasetReference'] == expected_ref,
              f'Unexpected project or location for {dataset}')
        datasets[dataset] = dict(location=record['location'], datasetReference=expected_ref)
    tables = {}
    for ref in (WORK, RETRACTIONS, f'{PROJECT}.{PROFILE_DATASET}.work_versions',
                f'{PROJECT}.{PROFILE_DATASET}.release_manifest'):
        record = show(ref.replace('.', ':', 1))
        tables[ref] = {key: record.get(key) for key in TABLE_FIELDS}
    archived = read(INSTITUTION_INPUTS)
    for ref, key, attributes in (
        (WORK, 'works', ('tableReference', 'type', 'numRows', 'lastModifiedTime', 'schema')),
        (RETRACTIONS, 'retractions', ('tableReference', 'type', 'schema')),
    ):
        for attr in attributes:
            check(tables[ref][attr] == archived[key][attr], f'Archived {key} {attr} changed')
    return dict(datasets=datasets, tables=tables, active_account_present=True, configured_project=PROJECT)


def verify_manifest(result):
    expected = read(PUBLISHED)['manifest']
    check(len(result) == 1, 'Expected one consolidated manifest row')
    for key in ('release_id', 'source', 'source_modified_ms', 'state', 'works', 'authorships', 'catalog_sha256',
                'anchor_2014_2024_sha256', 'anchor_2025_sha256', 'anchor_2026_sha256'):
        check(str(result[0][key]) == str(expected[key]), f'Consolidated manifest changed: {key}')
    return expected


def historical_queries(root, resolved):
    source = f'`{RETRACTIONS}`'
    historical_source = f"{source} FOR SYSTEM_TIME AS OF TIMESTAMP '{INDEX_RELEASE_TIME}'"
    check(resolved.read_text().count(source) == 2, 'Expected exactly two index references')
    index = root / 'historical_index.sql'
    comparison = root / 'reconcile_historical.resolved.sql'
    for path, sql in (
        (index, f'SELECT COUNT(*) AS index_rows FROM {historical_source}\n'),
        (comparison, resolved.read_text().replace(source, historical_source)),
    ):
        if path.exists():
            check(path.read_text() == sql, f'Pinned SQL changed: {path.name}')
        else:
            path.write_text(sql)
    return ('historical_index', index), ('reconcile_historical', comparison)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_directory', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--prepare', action='store_true', help='Resolve local SQL without Cloud access')
    mode.add_argument('--dry-run', action='store_true', help='Verify Cloud metadata and estimate both queries')
    parser.add_argument('--historical-index', action='store_true',
                        help='Use the index point in time for the institution release audit')
    args = parser.parse_args()
    os.umask(0o077)
    root = args.run_directory
    resolved = prepare(root)
    if args.prepare:
        return
    active = subprocess.check_output(['gcloud', 'auth', 'list', '--filter=status:ACTIVE',
                                      '--format=value(account)'], text=True).strip()
    configured = subprocess.check_output(['gcloud', 'config', 'get-value', 'project'], text=True).strip()
    check(active and configured == PROJECT, 'Unexpected active Cloud configuration')
    before = pin_metadata()
    save(root / 'metadata-before.json', before)
    stages = [('release_manifest', SQL / 'release_manifest.sql')]
    if args.historical_index:
        stages.extend(historical_queries(root, resolved))
    else:
        stages.append(('reconcile', resolved))
    for stage, statement in stages:
        prior = root / 'results' / f'{stage}.json'
        if prior.exists() and not args.dry_run:
            result = read(prior)
        else:
            result = query(root, stage, statement, dry_only=args.dry_run, destination=PROFILE_DATASET,
                           prior=PRIOR, extra_reads=(RETRACTIONS,))
        if args.dry_run:
            continue
        if stage == 'release_manifest':
            expected = verify_manifest(result)
        elif stage == 'historical_index':
            check(len(result) == 1 and str(result[0]["index_rows"]) == read(INSTITUTION_INPUTS)['retractions']['numRows'],
                  'Historical index row count differs from the release input')
        else:
            check(len(result) < 2000, 'Potential result truncation')
            check(sum(int(row['prior_release_rows']) for row in result) == int(expected['works']),
                  'Release work count mismatch')
            check(sum(int(row['prior_release_positions']) for row in result) == int(expected['authorships']),
                  'Release position count mismatch')
    save(root / 'metadata-after.json', pin_metadata())
    check(read(root / 'metadata-after.json') == before, 'Inputs changed during reconciliation')


if __name__ == '__main__':
    main()
