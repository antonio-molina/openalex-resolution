"""Reconcile the rules-only receipts and price the unsent request inventory."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path

from .extract import PROJECT, RATE, GIB, TIB, bq, check
from .publish_2026 import parse, read, show
from .rules_only_scale import PILOT, RELEASE
from .scope_reconciliation import save

INPUT_RATE = 0.275
OUTPUT_RATE = 1.65


def collect_sizes(root):
    with (root/'cost-ledger.csv').open() as f:
        jobs = {row['purpose']:row['job'] for row in csv.DictReader(f)
                if row['status']=='done' and row['purpose'].endswith('_temp')}

    def size(job):
        target = parse(bq('show','-j',job))['statistics']['query']['ddlTargetTable']
        check(target['projectId']==PROJECT and target['datasetId'].startswith('_'),
              'Unexpected temporary table destination')
        metadata = show(f"{PROJECT}:{target['datasetId']}.{target['tableId']}")
        return {key:metadata[key] for key in ('numRows','numBytes','creationTime','expirationTime')}

    with ThreadPoolExecutor(max_workers=5) as pool:
        save(root/'results/temp_sizes.json',dict(zip(jobs,pool.map(size,jobs.values()),strict=True)))


def audit(root):
    results = root/'results'
    baseline = read(RELEASE/'release.json')['manifest']
    pilot = read(PILOT/'summary.json')
    previous = pilot['cumulative_estimated_usd']
    work = read(results/'12work_check.json')[0]
    check(int(work['works']) == baseline['works'] and int(work['positions']) == baseline['authorships']
          and int(work['errors']) == 0, 'Scope and work version parity failed')
    packed = read(results/'35base_decisions.json')
    counts = Counter()
    for year in packed:
        counts.update({k:int(v) for k,v in year.items() if k != 'y'})
    check(counts['positions']==baseline['authorships'] and counts['grouped']==baseline['grouped_authorships']
          and counts['packed_unresolved']-baseline['standalone_unresolved']
            ==baseline['standalone_held']-counts['packed_held'], 'Preserved disposition parity failed')
    reconcile = {k:int(v) for k,v in read(results/'34request_reconcile.json')[0].items()}
    output = []
    cases = Counter()
    states = Counter()
    for i,year in enumerate(range(2026,2013,-1),40):
        receipt = read(results/f'{i:02}year_{year}.json')[0]
        check(int(receipt['year'])==year,'Year ordering mismatch')
        summary = Counter()
        for row in receipt['states']:
            states[row['state']] += int(row['positions'])
            summary.update({k:int(v) for k,v in row.items() if k!='state'})
        cases.update(summary)
        output.append(dict(year=year, states=receipt['states'], **summary,
                           **{k:int(v) for k,v in receipt['ai'].items()}))
    check(cases['positions']==counts['packed_unresolved'], 'Eligible case cohort did not reconcile')
    seed = Counter()
    for row in read(results/'39seed_checks.json'):
        seed.update({key:int(value) for key,value in row.items() if key!='y'})
    check(seed['unexpected_usable_orcid_seed_hits']==0 and
          seed['cases_with_unblocked_seed_candidate']<=seed['cases_with_examined_seed_candidate']
          <=cases['seed_retrieval_cases'], 'OpenAlex seed eligibility parity failed')
    variant = Counter()
    for row in read(results/'38variant_check.json'):
        variant.update({key:int(value) for key,value in row.items() if key!='y'})
    check(cases['ai_cases']==reconcile['cases']==reconcile['pattern_cases']
          and sum(r['new_patterns'] for r in output)==reconcile['unique_requests']
          and sum(r['new_uncached'] for r in output)==reconcile['unique_uncached']
          and sum(r['estimated_input_tokens'] for r in output)==reconcile['estimated_input_tokens'],
          'AI request cohort or annual request allocation failed reconciliation')
    check(read(root/'inputs-before.json')==read(root/'inputs-after.json'),'Inputs did not reconcile')
    paid = reconcile['unique_uncached']
    estimate_out = paid*pilot['ai_output_and_thinking_tokens']/pilot['ai_requests']
    inference = reconcile['estimated_input_tokens']*INPUT_RATE/1e6+estimate_out*OUTPUT_RATE/1e6

    with (root/'cost-ledger.csv').open() as f:
        ledger = list(csv.DictReader(f))
    jobs = [r for r in ledger if r['status'] in {'done','error'} and r['billed']]
    check({r['job'] for r in ledger if r['status']=='submitted'}=={r['job'] for r in jobs},
          'Unreconciled BigQuery jobs')
    billed = sum(int(r['billed']) for r in jobs)
    cost = billed*RATE/TIB
    path = results/'temp_sizes.json'
    storage = None
    if path.exists():
        verified_sizes = read(path)
        created = {r['purpose'] for r in jobs if r['status']=='done' and r['purpose'].endswith('_temp')}
        check(set(verified_sizes)==created,'Missing temporary table storage receipt')
        storage = sum(int(t['numBytes'])/GIB*max(0,int(t['expirationTime'])-int(t['creationTime']))
                      / (30*86400*1000)*0.10 for t in verified_sizes.values())
    spent = previous + cost + (storage or 0)
    return dict(works=baseline['works'], authorships=baseline['authorships'], preserved_grouped=counts['grouped'],
                preserved_unresolved=baseline['standalone_unresolved'], preserved_standalone_holds=baseline['standalone_held'],
                held_case_overlays=counts['packed_unresolved']-baseline['standalone_unresolved'],
                states=dict(states), cases=dict(cases), seed_lookup=dict(seed), requests=reconcile, annual=output,
                compatible_name_two_form_shadow=dict(variant),
                estimated_output_and_thinking_tokens=estimate_out,estimated_future_vertex_usd=inference,
                future_vertex_examples_usd={
                    'measured_min_output_length':reconcile['estimated_input_tokens']*INPUT_RATE/1e6+paid*32*OUTPUT_RATE/1e6,
                    'measured_max_output_length':reconcile['estimated_input_tokens']*INPUT_RATE/1e6+paid*49*OUTPUT_RATE/1e6,
                    'output_cap_at_estimated_input':reconcile['estimated_input_tokens']*INPUT_RATE/1e6+paid*256*OUTPUT_RATE/1e6,
                }, billed_bytes=billed,bigquery_jobs=len(jobs), estimated_analysis_usd=cost,
                estimated_temp_storage_upper_usd=storage,cumulative_estimated_usd=spent,
                remaining_usd=300-spent, ai_calls=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--collect-sizes',action='store_true')
    args = parser.parse_args()
    if args.collect_sizes:
        collect_sizes(args.directory)
    summary = audit(args.directory)
    save(args.directory/'summary.json',summary)
    print({k:v for k,v in summary.items() if k!='annual'})
