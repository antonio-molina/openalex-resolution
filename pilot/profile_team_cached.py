"""Reuse archived public ORCID and paper evidence on exact current authorship positions."""
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import argparse
import gzip
import json

from . import orcid_misalignment_evidence as registry
from .profile_team_public import classify, clear_wrong_claim, source
from .profile_team_scale import ROOT
from .publish_2026 import read
from .scope_reconciliation import save

PREVIOUS=Path('reports/orcid-misalignment-01')


def rows(path):
    with gzip.open(path,'rt') as f:
        for line in f:
            yield json.loads(line)


def micros(value):
    dt=datetime.fromisoformat(value)
    delta=dt.astimezone(timezone.utc)-datetime(1970,1,1,tzinfo=timezone.utc)
    return ((delta.days*86400+delta.seconds)*10**6+delta.microseconds)


def prepare():
    contexts=list(rows(ROOT/'contextual-orcid-conflicts.jsonl.gz'))
    needed={(c[k],c[t][:19]) for c in contexts for k,t in [('w','ts'),('qw','qts')]}
    old={}
    for r in rows(PREVIOUS/'candidate-history.ndjson.gz'):
        key=(r['w'],r['ts'][:19])
        if key in needed:
            old.setdefault(key,{})[r['ts']]=r
    owners=read(PREVIOUS/'public-orcid-evidence.json')
    public=read(PREVIOUS/'public-doi-evidence.json')
    sources={}
    cases=[]
    for c in contexts:
        has_proof=False
        for ref,w,k,ts,actual in [('a','w','k','ts','source_account'),('b','qw','qk','qts','evidence_account')]:
            records=old.get((c[w],c[ts][:19]),{})
            if len(records)!=1:
                continue
            r=next(iter(records.values()))
            i=int(c[k])
            docket=public.get(r['doi'],[])
            account=c[ref+'_account']
            names=owners.get(account,{}).get('names',[])
            raw=next((x for x in r['observations'] if int(x['k'])==i and x['account']==c[actual]),None)
            if raw and c[actual]==account and names and any(i in registry.align(
                   dict(r,account=account,observations=[dict(raw,k=i)]),doc,names) for doc in docket):
                position=(int(c[w]),i,micros(r['ts']),c[ref],account)
                sources[position]=dict(zip(('w','k','source_updated_at_us','profile_ref','account'),position))
                has_proof=True
        if has_proof:
            cases.append(c)
    save(ROOT/'cached-orcid-review-input.json',dict(positions=list(sources.values()),cases=cases))
    print(dict(cases=len(cases),cached_positions=len(sources)),flush=True)


def complete():
    inputs=read(ROOT/'cached-orcid-review-input.json')
    archived=read(PREVIOUS/'public-orcid-evidence.json')
    documents=read(PREVIOUS/'public-doi-evidence.json')
    raw=[source(r) for r in read(ROOT/'results/59f_cached_raw_confirmations.json')]
    counts={r['profile_ref']:r for r in read(ROOT/'results/59g_cached_profile_counts.json')}
    relevant={r[k] for r in inputs['cases'] for k in ('a_account','b_account') if r[k] in archived}
    owners={a:dict(data,names=data.get('names',[]),works=[],person_source=data['source'],works_source=data['source'])
            for a in relevant if (data:=archived[a])}
    for a in {r[k] for r in inputs['cases'] for k in ('a_account','b_account')}-owners.keys():
        owners[a]=dict(names=[],works=[],person_source='',works_source='')
    public=defaultdict(list)
    for r in raw:
        d=registry.clean_doi(r['doi'])
        public[d]=[dict(doc,authors=[dict(first=a['name'],last='',account=a['account'],
                         authenticated=a['authenticated'],unique_contacts=[]) for a in doc['authors']])
                   for doc in documents.get(d,[])]
    corrections={}
    keyed={}
    for r in raw:
        k=int(r['w']),int(r['k']),r['ts']
        keyed[(r['profile_ref'],*k)]=r
        if r['account'] in owners and (fix:=clear_wrong_claim(r,owners[r['account']],public[registry.clean_doi(r['doi'])])):
            corrections[k]=dict(fix,source_updated_at_us=int(r['source_updated_at_us']))
    review=[]
    for c in inputs['cases']:
        if not (c['a'] in counts and c['b'] in counts):
            continue
        case=dict(c,a_claims=int(counts[c['a']]['claims']),b_claims=int(counts[c['b']]['claims']))
        result=classify(case,keyed,owners,public,corrections)
        if result['outcome']=='unconfirmed_account_conflict':
            for side in ('a','b'):
                claims=case[f'{side}_claims']
                verified={int(x['source_updated_at_us']) for x in corrections.values() if
                          x['profile_ref']==case[side] and x['prior_effective_orcid']==case[f'{side}_account']}
                positions=[x for x in corrections.values() if x['profile_ref']==case[side] and
                           x['prior_effective_orcid']==case[f'{side}_account']]
                if claims and len(positions)==claims and verified:
                    eliminated=case[f'{side}_account']
                    result.update(outcome='verified_misalignment_removed',accounts_eliminated=[eliminated],
                      explanation='Every effective occurrence of this account on the affected profile matches a public record that assigns it to a separate author. The merged profiles also share compatible names, a specific institution, a research subfield and recurring collaborators.',
                      sources=sorted({u for x in positions for u in x['sources']}))
                    break
        review.append(result)
    save(ROOT/'cached-orcid-public-review.json',dict(coverage=dict(prior_cache_cases=len(inputs['cases']),
        verified_exact_raw_positions=len(raw)),accounts=owners,results=review,corrections=list(corrections.values())))
    print(dict(cases=len(review),corrections=len(corrections)),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--complete',action='store_true')
    args=parser.parse_args()
    (complete if args.complete else prepare)()
