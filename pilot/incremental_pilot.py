"""Run a small offline incremental replay against archived OpenAlex publications."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path

from .authorship_review import saved_decisions
from .authorship_review_cases import ROOT, archived_batch, prepare_batch, read
from .evidence import orcid, read_extract, require, yes
from .incremental_review import POLICY, read_saved, resolve_batch


def cohort(reports, saved):
    archive = archived_batch(reports, all_panel=True)
    split_pool = {c['case_id'] for c in prepare_batch(archived_batch(reports)).values()}
    rows = {(r['id'], int(r['k'])): r for r in read_extract(reports/'pilot-01')}
    items = dict(zip(prepare_batch(archive), archive['cases'], strict=True))
    strata = defaultdict(list)
    contexts = {}
    covered_decisions = set()
    for case_id, item in sorted(items.items()):
        row = rows[item['paper']['work_id'], item['author_offset']]
        account = orcid(row['raw_orcid'])
        repeated = yes(row['repeated_account'])
        sensitive = yes(row['flag']) or row['kind'] == 'retraction'
        contexts[case_id] = dict(scope_checked=bool(account and row['account_names'] is not None),
                                 other_unchecked_names=int(row['account_names'] or 0) != 1,
                                 observed_name_count=int(row['account_names'] or 0),
                                 repeated_work=repeated, sensitive=sensitive)
        if case_id in saved:
            strata['saved_review'].append(case_id)
            covered_decisions.add(case_id)
        elif item['review_flags'] or repeated or sensitive:
            strata['guarded'].append(case_id)
        elif not account:
            strata['missing_orcid'].append(case_id)
        elif any(orcid(p['orcid']) == account for p in item['candidates']):
            strata['same_account_candidate'].append(case_id)
        elif item['candidates']:
            strata['other_candidates'].append(case_id)
        else:
            strata['no_candidates'].append(case_id)

    selected = {}
    for stratum, case_ids in sorted(strata.items()):
        # Prefer separate accounts and name blocks, with no sampling based on assignments.
        seen = set()
        for case_id in case_ids:
            item = items[case_id]
            grouping = orcid(item['raw_author'].get('orcid')) or item['raw_author'].get('name')
            if stratum != 'saved_review' and grouping in seen:
                continue
            seen.add(grouping)
            selected[case_id] = stratum
            if len(seen) == 4 or sum(s == stratum for s in selected.values()) == 4:
                break
    batch = dict(archive, batch_id='incremental-archived-2026-01',
                 cases=[items[k] for k in selected], account_context={k: contexts[k] for k in selected})
    return batch, dict(strata=selected, available_by_stratum={k: len(v) for k,v in sorted(strata.items())},
                       saved_in_store=len(saved), saved_matching_pool=len(covered_decisions),
                       review_queue_overlap=len(set(selected) & split_pool))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='Fresh private run directory')
    parser.add_argument('--batch', type=Path, help='Optional prepared evidence batch')
    parser.add_argument('--decisions', type=Path, default=ROOT/'reports/authorship-review/decisions.sqlite3')
    args = parser.parse_args()
    require(not args.output.exists(), 'Choose a fresh output directory')
    with read_saved(args.decisions) as db:
        saved = saved_decisions(db) if db is not None else {}
        if args.batch:
            batch = read(args.batch)
            sampling = {'saved_in_store': len(saved), 'strata': {}}
        else:
            batch, sampling = cohort(ROOT/'reports', saved)
        require(0 < len(batch['cases']) <= 24, 'A pilot batch must contain 1–24 authorships')
        assignments = resolve_batch(batch, db)
        reversed_batch = dict(batch, cases=list(reversed(batch['cases'])))
        replay = resolve_batch(reversed_batch, db)
    require({r['case_id']:r for r in replay} == {r['case_id']:r for r in assignments}, 'Order replay differs')
    require(all(bool(r['profile_ref']) == (r['action'] in ('existing_profile', 'new_profile'))
                and r['explanation'] for r in assignments), 'Missing disposition or explanation')
    require(len(assignments) == len(batch['cases']), 'Occurrence count differs')
    summary = dict(policy=POLICY, batch_id=batch['batch_id'], snapshot=batch['snapshot'],
                   catalog_revision=batch['catalog_revision'], authorships=len(assignments),
                   counts=dict(Counter(r['action'] for r in assignments)),
                   reasons=dict(Counter(r['reason'] for r in assignments)),
                   reused_saved_reviews=sum(r['reason']=='saved_review' for r in assignments),
                   unique_new_profiles=len({r['profile_ref'] for r in assignments if r['action']=='new_profile'}),
                   input_order_replay_equal=True, new_cloud_cost_usd=0, sampling=sampling)
    args.output.mkdir(parents=True)
    write(args.output/'batch.json', batch)
    write(args.output/'assignments.json', assignments)
    write(args.output/'summary.json', summary)
    # Exact evidence fingerprints are preserved while narrowing the UI queue.
    pending = {r['case_id'] for r in assignments if not r['profile_ref']}
    write(args.output/'review-batch.json', dict(batch, cases=[r for k,r in zip(prepare_batch(batch), batch['cases'])
                                                              if k in pending]))
    print(json.dumps({k:v for k,v in summary.items() if k != 'sampling'}, indent=2))


if __name__ == '__main__':
    main()
