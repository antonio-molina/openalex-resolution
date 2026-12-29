"""Small rules-only team and exact-work version shadow pilot."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
import os

from .extract import GIB, HEADER, RATE, TIB, REGION, check, run
from .institution_extract import WORK
from .profile_equilibrium import ledger, ref_of
from .profile_broader_scale import ROOT as PRIOR_RUN
from .profile_outward_scale import ROOT as OUTWARD
from .publish_broader_prepare import ROOT as PUBLISHED
from .publish_2026 import digest, read, show
from .publish_replay import write_sql
from .publish_seed_promotions import FIELDS, metadata
from .scope_reconciliation import save

ROOT = Path('reports/profile-two-arm-pilot-01')
SQL = Path(__file__).with_name('profile_two_arm_sql')
TOTAL = 10
STORAGE_RESERVE = .70
FEASIBILITY_CAP = 4.75
MIN_FEASIBLE_SOURCES = 10


def account_storage(filename='temporary-storage.json'):
    def size(path):
        ref = ref_of(ROOT, path.stem)
        return path.stem, int(show(ref.replace('.', ':', 1))['numBytes'])

    with ThreadPoolExecutor(max_workers=8) as pool:
        sizes = dict(pool.map(size, (ROOT / 'results').glob('*_temp.json')))
    result = dict(tables=sizes, one_day_estimated_usd=sum(sizes.values()) / GIB * .10 / 30)
    save(ROOT / filename, result)
    return result

def wire():
    release = read(PUBLISHED / 'release.json')
    check(release['manifest']['state'] == 'validated', 'Expected the validated round 10 release')
    prep = read(PUBLISHED / 'prepare/source-refs.json')
    prior_pins = read(PUBLISHED / 'inputs-after.json')
    refs = dict(final=prep['final10'], raw=WORK,
                works=next(ref for ref in read(OUTWARD / 'inputs-before.json') if ref.endswith('_lm_works')))
    refs['manifest'] = release['dataset'] + '.release_manifest'
    refs['features'] = ref_of(OUTWARD, '12features_temp')
    pins = {}
    for ref in refs.values():
        obj = show(ref.replace('.', ':', 1))
        check(obj['location'] == REGION, f'Unexpected location for {ref}')
        pins[ref] = prior_pins.get(ref, {k: obj[k] for k in FIELDS if k in obj})
    check(int(pins[refs['final']]['numRows']) == 245510500 and
          int(pins[refs['manifest']]['numRows']) == 1, 'Expected the complete round 10 snapshot')
    return refs, metadata(pins)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--end', type=int, default=18)
    args = parser.parse_args()
    os.umask(0o077)
    for folder in ('sql', 'results'):
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
    if not (ROOT / 'cost-ledger.csv').exists():
        (ROOT / 'cost-ledger.csv').write_text(HEADER + '\n')
    refs, pins = wire()
    save(ROOT / 'inputs-before.json', pins)
    if args.end >= 20:
        feasibility = read(ROOT / 'results/18_feasibility.json')[0]
        active = sorted(row['arm'] for row in feasibility['candidates']
                        if int(row['sources']) >= MIN_FEASIBLE_SOURCES)
        check(active and set(active) <= {'alias', 'team'}, 'No arm passed feasibility')
        refs['active_arms'] = ','.join(f"'{arm}'" for arm in active)
        refs['control'] = ref_of(PRIOR_RUN, '72_portfolio_edges_temp')
        refs['separations'] = ref_of(PRIOR_RUN, '72_separations_temp')
        for key in ('control', 'separations'):
            ref = refs[key]
            obj = show(ref.replace('.', ':', 1))
            check(obj['location'] == REGION, f'Unexpected location for {ref}')
            pins[ref] = {k: obj[k] for k in FIELDS if k in obj}
        save(ROOT / 'validation-inputs.json', pins)
        save(ROOT / 'feasibility-gate.json', dict(active=active, minimum_sources=MIN_FEASIBLE_SOURCES))
    if args.end >= 36:
        ref = read(PUBLISHED / 'release.json')['dataset'] + '.provisional_names'
        obj = show(ref.replace('.', ':', 1))
        check(obj['location'] == REGION, 'Unexpected name view location')
        refs['provisional_names'] = ref
        pins[ref] = {k: obj[k] for k in FIELDS if k in obj}
        save(ROOT / 'review-inputs.json', pins)
    prior = read(PUBLISHED / 'complete-cost-summary.json')['cumulative_estimated_usd']
    save(ROOT / 'budget-plan-revised.json', dict(prior_usd=prior, cap_usd=TOTAL, global_cap_usd=200,
                                      temporary_storage_reserve_usd=STORAGE_RESERVE,
                                      feasibility_analysis_cap_usd=FEASIBILITY_CAP, ai_calls=0))
    plan = {'10start': 'SELECT 1 AS session_ready'}
    plan.update({p.stem: p.read_text() for p in SQL.glob('*.sql') if int(p.stem[:2]) <= args.end})
    for name, text in sorted(plan.items()):
        for key, ref in refs.items():
            text = text.replace(f'__{key.upper()}__', ref)
        path = write_sql(ROOT / 'sql', name, text)
        if (ROOT / 'results' / f'{name}.json').exists():
            check(any(x['purpose'] == name and x['status'] == 'done' and x['sha256'] == digest(path)
                      for x in ledger(ROOT)), 'Saved result differs from the ledger')
            continue
        storage = STORAGE_RESERVE
        estimate = ROOT / 'temporary-storage-first-pass.json'
        if int(name[:2]) == 37 and estimate.exists():
            measured = read(estimate)['one_day_estimated_usd']
            check(measured < .01, 'Recheck the pilot storage envelope')
            storage = .10
        run(ROOT, prior, path, extra_reads=pins, cumulative_limit=200,
            analysis_limit=(FEASIBILITY_CAP if int(name[:2]) <= 18 else TOTAL - storage),
            storage_reserve=storage)
    if args.end <= 18:
        print(read(ROOT / 'results/18_feasibility.json'), flush=True)
    if args.end == 37:
        account_storage()
    save(ROOT / f'inputs-after-{args.end}.json', metadata(pins))
    print(sum(int(x['billed'] or 0) for x in ledger(ROOT)) * RATE / TIB, flush=True)


if __name__ == '__main__':
    main()
