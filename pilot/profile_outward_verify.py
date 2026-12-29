"""Public verification of the outward pilot's frozen diagnostic panel."""
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os

from . import orcid_misalignment_evidence as registry
from .established_retrieval_large_truth import collect, ownership
from .established_retrieval_publishers import compare_public
from .likely_match_truth import FrozenService
from .profile_outward import ROOT
from .publish_2026 import read
from .scope_reconciliation import save


def cases():
    return [json.loads(row['payload']) for row in read(ROOT/'results/26review.json')]


def row(r):
    return dict(r,raw_name=r['block'],raw_orcid=r.get('account'))


def peers(case):
    return [row(p) for p in (case['peers'] or [])]


def main():
    os.umask(0o077)
    examples=cases()
    eligible=[r for r in examples if r['outcome']=='newly_established'][:60]
    needed={registry.clean_doi(r['doi']) for c in examples for r in
            [c,*c['last_five'],*(c['runner_works'] or []),*(c['peers'] or [])]}
    needed.discard(None)
    path=ROOT/'publisher-evidence.json'
    if path.exists():
        packet=read(path)
        public=defaultdict(list,packet['records'])
        coverage=packet['coverage']
    else:
        public,coverage=collect(sorted(needed),root=ROOT,with_titles=True)
    registry.ROOT=ROOT
    service=FrozenService('orcid',.25)
    def verify(case):
        incoming=row(case)
        witnesses=peers(case)
        initial=compare_public(incoming,witnesses,public)
        conflicts=[p for p in initial['pairs'] if p['reason']=='different_published_orcids_identity_conflict_requires_confirmation']
        if initial['verdict']!='verified_mismatch' and conflicts:
            initial.update(verdict='conflicting_public_identifiers',reason='published_author_account_disagreement',
                           sources=sorted({s for pair in conflicts for s in pair['sources']}))
        elif initial['verdict'] not in ('verified_match','verified_mismatch'):
            initial.update(ownership(service,dict(account=case['account'],profile=dict(account=case['anchor_account'])),
                                     incoming,witnesses,public) or {})
        return dict(w=case['w'],k=case['k'],ts=case['ts'],without_orcid=case['account'] is None,**initial)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(verify,eligible))
    save(ROOT/'independent-truth.json',dict(coverage=coverage,decisions=results,
         verdict_counts=dict(Counter(r['verdict'] for r in results))))
    print(dict(reviewed=len(results),verdicts=dict(Counter(r['verdict'] for r in results)),**coverage),flush=True)


if __name__ == '__main__':
    main()
