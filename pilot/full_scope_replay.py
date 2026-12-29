"""Replay exact importer scope against pinned published decisions without publishing."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess

from .consolidate_profiles import PUBLISHED
from .extract import PROJECT, check
from .institution_extract import IMPORTER, PROFILE_DATASET, RETRACTIONS, importer_where
from .publish_2026 import digest, query, read
from .scope_reconciliation import SQL as SCOPE_SQL, pin_metadata, save, verify_manifest

SQL = Path(__file__).resolve().parents[1] / 'sql' / '04-replay'
SCOPE = Path('reports/works-raw-scope-01')
CATALOG = Path('reports/profile-consolidation-2014-2026')
BASELINE = dict(works=54_428_517, authorships=245_444_088)
DELTA = dict(works=11_284, authorships=43_983)
WORK_ID = re.compile(r'https://openalex.org/W[1-9][0-9]*')


def write_sql(path, sql):
    if path.exists():
        check(path.read_text() == sql, f'Pinned SQL changed: {path.name}')
    else:
        path.write_text(sql)
    return path


def scope_sql(root):
    receipt = read(SCOPE / 'scope-receipt.json')
    template = (SCOPE_SQL / 'reconcile.sql').read_text()
    predicate = importer_where(IMPORTER)
    check(digest(IMPORTER) == receipt['importer_sha256'] and predicate == receipt['exact_resolved_where'],
          'Importer predicate changed since approved reconciliation')
    check(digest(SCOPE_SQL / 'reconcile.sql') == receipt['template_sha256'], 'Approved scope SQL changed')
    head = template.split('\nSELECT status, eligibility_branch, latest_year,')
    check(len(head) == 2, 'Expected exactly one terminal scope summary')
    return write_sql(root / 'scope.resolved.sql', head[0].replace('__IMPORTER_WHERE__', predicate)
                     + '\n' + (SQL / 'scope_summary.sql').read_text())


def verified_scope(rows):
    counts = Counter()
    works = {}
    ineligible = {'latest_fails_importer_where', 'latest_passes_importer_outside_project_dates'}
    for row in rows:
        status = row['status']
        n = int(row['works'])
        prior = int(row['prior_release_rows'])
        if status == 'eligible_latest_already_released':
            check(prior == n, 'Released work missing from replay')
            check(int(row['authorships']) == int(row['prior_release_positions']), 'Released byline count changed')
            counts.update(works=n, authorships=int(row['authorships']))
        elif status == 'eligible_latest_missing_from_release':
            check(prior == 0 and row['eligibility_branch'] == 'indexed_doi_only', 'Unexpected eligible cohort')
            check(n == len(row['new_works']), 'Missing work export is incomplete')
            for work in row['new_works']:
                work_id = work['work_id']
                check(WORK_ID.fullmatch(work_id) and work_id not in works and work['authors_count'] is not None,
                      'Unexpected or duplicate new work key')
                works[work_id] = work
        else:
            check(status in ineligible and prior == 0, f'Scope reconciliation requires review: {status}')
    check(counts == BASELINE, 'Published baseline parity failed')
    check(dict(works=len(works), authorships=sum(int(row['authors_count']) for row in works.values())) == DELTA,
          'Replay delta differs from approved scope')
    return works


def runner(root, args, before):
    prior = read(SCOPE / 'summary.json')['cumulative_estimated_usd']

    def run(stage, path):
        out = root / 'results' / f'{stage}.json'
        if out.exists():
            return read(out)
        return query(root, stage, path, destination=PROFILE_DATASET, prior=prior, extra_reads=(RETRACTIONS,))

    verify_manifest(run('release_manifest', SCOPE_SQL / 'release_manifest.sql'))
    additions = verified_scope(run('scope', scope_sql(root)))
    save(root / 'new-work-keys.json', additions)
    if args.scope_only:
        return
    from .full_scope_replay_bundle import finish
    finish(root, run, additions)
    after = pin_metadata()
    check(after == before, 'Cloud inputs changed during replay')
    save(root / 'metadata-after.json', after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_directory', type=Path)
    parser.add_argument('--scope-only', action='store_true', help='Complete the full work inventory and version stage')
    args = parser.parse_args()
    os.umask(0o077)
    root = args.run_directory
    (root / 'results').mkdir(parents=True, exist_ok=True)
    (root / 'publication-ledger.jsonl').touch(exist_ok=True)
    check(subprocess.check_output(['gcloud', 'config', 'get-value', 'project'], text=True).strip() == PROJECT
          and subprocess.check_output(['gcloud', 'auth', 'list', '--filter=status:ACTIVE',
                                       '--format=value(account)'], text=True).strip(),
          'Unexpected Cloud configuration')
    before = pin_metadata()
    check(before == read(SCOPE / 'metadata-after.json'), 'Scope input generations changed after approval')
    save(root / 'metadata-before.json', before)
    runner(root, args, before)


if __name__ == '__main__':
    main()
