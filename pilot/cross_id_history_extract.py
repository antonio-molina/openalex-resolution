"""Read-only, byte-capped current-release extract for cross-ID validation."""
import argparse
import csv
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, check, run
from .full_export import temporary_table
from .institution_extract import IMPORTER, WORK
from .newest_profile_pilot import inputs as prior_inputs
from .post_correction import fingerprint
from .publish_2026 import digest, read
from .publish_replay import write_sql
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT = Path('reports/cross-id-history-validation-01')
BASE = Path('reports/publish-account-subgroups-scale-2014-2026-v1')
DRAFT = Path('reports/account-subgroups-scale-01')
SQL = Path(__file__).with_name('cross_id_history_sql')
LIMIT = 25


def inputs():
    release = read(BASE / 'release.json')['manifest']
    check(release['state'] == 'validated' and release['importer_sha256'] == digest(IMPORTER),
          'Release or exact importer definition differs')
    _, older_refs, older_pins = prior_inputs()
    refs = {key: older_refs[key] for key in ('scope', 'names', 'affiliations', 'teams')}
    pins = {ref: older_pins[ref] for ref in refs.values()}
    stage = '11corpus_temp'
    corpus = temporary_table(read(DRAFT / 'results' / f'{stage}.json')['job']).replace(':', '.', 1)
    storage = read(DRAFT / 'temporary-storage.json')['tables'][stage]
    pins[corpus] = {key: storage[key] for key in ('numRows', 'numBytes', 'expirationTime')}
    refs.update(base=f"{PROJECT}.{release['release_id']}", raw=WORK, corpus=corpus)
    pins[WORK] = read(BASE / 'inputs-after.json')[WORK]
    schema = read(BASE / 'output-schema.json')
    for table in ('release_manifest', 'authorship_assignments', 'work_versions', 'group_profiles',
                  'profile_redirects', 'case_profile_holds', 'multiple_orcid_holds', 'account_merge_routes',
                  'orcid_corrections'):
        pins[f"{refs['base']}.{table}"] = schema[table]
    return release, refs, pins


def main(end):
    check(subprocess.check_output(['gcloud', 'config', 'get-value', 'project'], text=True).strip() == PROJECT
          and subprocess.check_output(['gcloud', 'auth', 'list', '--filter=status:ACTIVE',
                                       '--format=value(account)'], text=True).strip(),
          'Unexpected Cloud configuration')
    release, refs, pins = inputs()
    before = fingerprint(pins)
    (ROOT / 'results').mkdir(mode=0o700, parents=True, exist_ok=True)
    (ROOT / 'sql').mkdir(exist_ok=True)
    ledger = ROOT / 'cost-ledger.csv'
    if not ledger.exists():
        ledger.write_text(HEADER + '\n')
    pin_file = ROOT / 'inputs-before.json'
    if pin_file.exists():
        check(read(pin_file) == before, 'Existing run inputs changed')
    else:
        save(pin_file, before)
    prior = read(BASE / 'cost-summary.json')['cumulative_estimated_usd']
    save(ROOT / 'budget.json', dict(limit_usd=150, prior_usd=prior, analysis_limit_usd=LIMIT,
                                    release=release['release_id']))
    stages = {'00release_manifest': f"SELECT * FROM `{refs['base']}.release_manifest`",
              '10start': 'SELECT 1 AS session_ready'}
    stages.update({p.stem: p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2]) <= end})
    for name, sql in sorted(stages.items()):
        for key, ref in refs.items():
            sql = sql.replace(f'__{key.upper()}__', ref)
        path = write_sql(ROOT / 'sql', name, sql)
        receipt = ROOT / 'results' / f'{name}.json'
        if receipt.exists():
            with ledger.open() as stream:
                check(any(r['purpose'] == name and r['status'] == 'done' and r['sha256'] == digest(path)
                          for r in csv.DictReader(stream)), 'Saved result differs from the query')
        else:
            run(ROOT, prior, path, extra_reads=pins, analysis_limit=LIMIT, cumulative_limit=150,
                minimum_cap=192 * 2**20)
        if name == '00release_manifest':
            item = read(receipt)[0]
            check(all(str(item[k]) == str(v) for k, v in release.items() if k != 'validated_at'),
                  'Published manifest differs')
        if name == '12corpus_audit':
            item = {k: int(v) for k, v in read(receipt)[0].items()}
            held = release['existing_assigned_holds']
            check(item == dict(positions=release['authorships'], held=held,
                               grouped=release['established_bylines'] - held, provisional=release['provisional_bylines'],
                               corrected=release['orcid_corrections'], correction_error=0),
                  'Reconstructed membership differs from published totals')
        if name == '23redirect_audit':
            item = {k: int(v) for k, v in read(receipt)[0].items()}
            check(item['retired_references'] == 0 and item['positions'] == item['evidence_rows']
                  and item['panel_size'] == 1140, 'Evidence scope or terminal reference audit failed')
    if end >= 23:
        check(fingerprint(pins) == before, 'An input changed during extraction')
        save(ROOT / 'inputs-after.json', before)
        storage_receipt(ROOT)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end', type=int, default=23)
    main(parser.parse_args().end)
