"""Run a paired established-first pilot on the frozen convergence input."""
import argparse
import os
from pathlib import Path
import subprocess

from .extract import HEADER, PROJECT, REGION, RATE, TIB, check, run
from .institution_extract import WORK
from .likely_match_convergence import ROOT as CONTROL
from .likely_match_scale import ROOT as FEATURES, SQL as FEATURE_SQL
from .provisional_seed_scale_udf import name_source
from .profile_equilibrium import ledger, ref_of
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .publish_seed_promotions import metadata
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save

ROOT = Path('reports/established-retrieval-pilot-01')
SQL = Path(__file__).with_name('established_retrieval_sql')
TABLES = {
    'draft': (CONTROL, '45final_temp'),
    'decisions': (CONTROL, '52decisions_temp'),
    'routes': (CONTROL, '44routes_temp'),
    'manual': (CONTROL, '17manual_temp'),
    'works': (FEATURES, '11work_context_temp'),
    'features': (FEATURES, '16positions_temp'),
}
CAP = 10
STORAGE_RESERVE = 1
CUMULATIVE_CAP = 150


def main(end, *, root=ROOT, overrides=None, prior_receipt=None, cap=CAP, extra_tables=None, use_base_sql=True, storage_reserve=STORAGE_RESERVE):
    check(subprocess.check_output(['gcloud', 'config', 'get-value', 'project'], text=True).strip() == PROJECT
          and subprocess.check_output(['gcloud', 'auth', 'list', '--filter=status:ACTIVE',
                                       '--format=value(account)'], text=True).strip(),
          'Unexpected Cloud configuration')
    os.umask(0o077)
    (root / 'results').mkdir(parents=True, exist_ok=True)
    (root / 'sql').mkdir(exist_ok=True)
    receipt = root / 'cost-ledger.csv'
    if not receipt.exists():
        receipt.write_text(HEADER + '\n')
    control = read(CONTROL / 'summary.json')
    prior = read(prior_receipt)['cumulative_estimated_usd'] if prior_receipt else control['cost']['cumulative_estimated_usd']
    check(prior + cap <= CUMULATIVE_CAP and not control['published'], 'Unexpected budget or control state')
    saved = read(CONTROL / 'inputs-after.json')
    refs = {key: ref_of(*value) for key, value in (TABLES | (extra_tables or {})).items()}
    refs['raw'] = WORK
    pins = {WORK: saved[WORK], **{ref: pin for ref, pin in saved.items()
                                 if ref.startswith(PROJECT + '.' + control['baseline'] + '.')}}
    for ref in refs.values():
        if ref not in pins:
            obj = show(ref.replace('.', ':', 1))
            check(obj['location'] == REGION, 'Unexpected region')
            pins[ref] = {k: obj[k] for k in ('etag', 'numRows', 'schema', 'expirationTime')}
    check(int(pins[refs['draft']]['numRows']) == control['positions']['positions']
          and int(pins[refs['features']]['numRows']) == control['positions']['positions'],
          'The baseline and exact feature positions differ')
    before = metadata(pins)
    pin_file = root / 'inputs-before.json'
    if pin_file.exists():
        check(read(pin_file) == before, 'Existing run inputs changed')
    else:
        save(pin_file, before)
    save(root / 'budget-plan.json', dict(baseline=control['baseline'], comparator_sha256=digest(CONTROL/'summary.json'),
         prior_estimated_usd=prior, run_cap_usd=cap, analysis_cap_usd=cap-storage_reserve,
         storage_reserve_usd=storage_reserve, cumulative_cap_usd=CUMULATIVE_CAP, ai_calls=0))
    udf = name_source() + '\n' + (FEATURE_SQL/'name-guard.js').read_text()
    stages = {'10start': 'SELECT 1 AS session_ready'}
    if end >= 17:
        stages['16z_name_guard_udf'] = (
            "CREATE TEMP FUNCTION likely_name_guard(payload STRING) RETURNS STRING LANGUAGE js AS r'''"+udf+"'''")

    templates = {p.stem:p for p in SQL.glob('*.sql')} if use_base_sql else {}
    if overrides:
        templates.update({p.stem:p for p in overrides.glob('*.sql')})
    stages.update({name:p.read_text() for name,p in templates.items() if int(name[:2])<=end})
    for name, sql in sorted(stages.items()):
        for key, ref in refs.items():
            sql = sql.replace(f'__{key.upper()}__', ref)
        path = write_sql(root/'sql', name, sql)
        if (root/'results'/f'{name}.json').exists():
            check(any(x['purpose'] == name and x['status'] == 'done' and x['sha256'] == digest(path)
                      for x in ledger(root)), 'Saved stage differs from its receipt')
        else:
            run(root, prior, path, extra_reads=pins, analysis_limit=cap-storage_reserve,
                cumulative_limit=CUMULATIVE_CAP, storage_reserve=storage_reserve, allow_temp_function=True)
    if end >= 90:
        check(metadata(pins) == before, 'Pinned input changed')
        save(root/'inputs-after.json', before)
        storage_receipt(root)
        billed = sum(int(r['billed'] or 0) for r in ledger(root))
        analysis = billed*RATE/TIB
        storage = read(root/'temporary-storage.json')['estimated_usd_through_expiry']
        check(analysis + storage <= cap, 'Pilot budget exceeded')
        save(root/'cost-summary.json', dict(billed_bytes=billed, analysis_usd=analysis,
             temporary_storage_usd=storage, incremental_estimated_usd=analysis+storage,
             prior_estimated_usd=prior, cumulative_estimated_usd=prior+analysis+storage,
             remaining_usd=CUMULATIVE_CAP-prior-analysis-storage, run_cap_usd=cap, ai_calls=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--end', type=int, default=99)
    main(parser.parse_args().end)
