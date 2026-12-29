"""Paired history comparison for the stratified eligible works_raw sample."""
import argparse
from collections import Counter, defaultdict
import csv
import os
from pathlib import Path

from . import adjudication_benchmark as benchmark, adjudication_citations, adjudication_prompt
from .adjudication_context import catalog_affiliation, paper_date
from .adjudication_rich_evidence import observed_affiliations
from .authorship_review_cases import digest, read
from .automation_vertex import INPUT_USD_PER_MILLION, LIMIT, MODEL, OUTPUT_USD_PER_MILLION, REGION, VertexAdjudicator
from .compatible_names import compare
from .evidence import norm, orcid, require, yes
from .missing_orcid import affiliation_words
from .orcid_review import doi
from .representative_history_extract import BUDGET_SOURCE
from .rules import full_name

ARMS = ('one_peer','richer_history')
MAX_REQUESTS_PER_ARM = 96


def offset(row):
    return int(row['w']), int(row['k'])


def sql_cost(root):
    with (root/'cost-ledger.csv').open() as stream:
        return float(list(csv.DictReader(stream))[-1]['cumulative_usd'])


def build(root):
    results = root/'results'
    audit, = read(results/'37sample_integrity.json')
    require(int(audit['covered_population'])==245488071 and int(audit['departure_count'])==0 and
            audit['required_positions']==audit['extracted_positions']==audit['distinct_details'],
            'Sample did not reconcile to the exact pinned population and bylines')
    names = {offset(r):r for r in read(results/'36details_export.json')}
    histories = defaultdict(list)
    for h in read(results/'35history_export.json'):
        histories[offset(h)].append(h)
    sample = [dict(s,has_orcid=yes(s['has_orcid'])) for s in read(results/'34sample_export.json')]
    strata = Counter((s['era'],s['has_orcid'],s['lifecycle']) for s in sample)
    output = []
    for s in sample:
        target = names[offset(s)]
        stratum = (s['era'],s['has_orcid'],s['lifecycle'])
        require(s['has_orcid']==bool(orcid(target['raw_orcid'])), 'SQL and Python ORCID checksum disagree')
        choices = []
        raw_aff = {affiliation_words(x) for x in target['raw_affiliations'] if x}
        for h in histories[offset(s)]:
            if s['lifecycle']=='grouped':
                require(yes(h['grouped_control']) and h['ref']==s['published_profile'],'Invalid grouped holdout')
            peers = [names[offset(x)] for x in h['peers']]
            require(all(p['ts']==x['ts'] and doi(p['doi'])!=doi(target['doi'])
                        for p,x in zip(peers,h['peers'],strict=True)), 'Candidate history leaked the target')
            features = {}
            for arm in ARMS:
                history = peers[:1] if arm=='one_peer' else peers
                f = benchmark.feature(target,history,'masked_context',{}, {})
                f['candidate_ref'] = h['ref']
                aliases = [alias for alias in h['names'] if alias]
                compatible = {compare(target['raw_name'],alias)[0] for alias in aliases}
                if 'conflict' in compatible:
                    break
                f['exact_full_name'] = full_name(norm(target['raw_name'])) and norm(target['raw_name']) in aliases
                f['compatible_full_name'] = f['compatible_full_name'] or yes(h['compatible_full_name'])
                profile = dict(affiliations=observed_affiliations(history)) if arm=='richer_history' else dict(affiliations=[])
                rich = f['rich_context']
                rich['catalog_affiliation'] = catalog_affiliation(profile,raw_aff,paper_date(target['pub']))
                features[arm] = f
            if len(features)!=2:
                continue
            f = features['richer_history']
            rich=f['rich_context']
            if yes(h['seed_requires_corroboration']) and not (f['compatible_full_name'] or f['raw_affiliation_match']
                      or f['shared_rare_collaborators'] or rich['catalog_affiliation']=='observed_date_match'):
                continue
            choices.append(dict(ref=h['ref'],profile_account=orcid(h['candidate_orcid']),peers=peers,
                                features=features))
        choices.sort(key=lambda c:(not c['features']['richer_history']['exact_full_name'],
                    not c['features']['richer_history']['compatible_full_name'],c['ref']))
        n = len(choices)
        truncated = n>12
        for c in choices[:12]:
            for f in c['features'].values():
                f['case_context'] = dict(search_complete=True,shortlist_truncated=truncated,
                    has_usable_raw_orcid=False,has_raw_affiliation=bool(raw_aff),
                    candidate_count=n,eligible_candidate_count=n)
        # Exact raw account decisions, holds and cases with no candidate remain in the population denominator.
        # Grouped holdouts are analytical controls with all target account features masked.
        output.append(dict(case_id=digest([target['id'],target['ts'],int(target['k'])])[:20],
            stratum=stratum,population=int(s['population']),weight=int(s['population'])/strata[stratum],
            lifecycle=s['lifecycle'],has_orcid=s['has_orcid'],gate=s['gate'],eligible_candidates=n,
            target=target,candidates=choices[:12]))
    return output


def propose(root, submit):
    cases=build(root)
    benchmark.write(root/'frozen-panel.json',cases)
    storage=read(root/'temporary-storage.json')['estimated_usd_through_expiry']
    prior=read(BUDGET_SOURCE)['cumulative_estimated_usd']+sql_cost(root)+storage
    request_cases=[c for c in cases if c['candidates']]
    require(len(request_cases)<=MAX_REQUESTS_PER_ARM,
            'Sample exceeds the predeclared history request envelope')
    chunks=(len(request_cases)+LIMIT-1)//LIMIT
    require(prior+2*chunks*0.10<=300,'Combined AI planning cap exceeded')
    receipts,cache,out={},{},[]
    for arm in ARMS:
        models=[VertexAdjudicator(root/arm/f'chunk-{i+1}'/'ai',send=submit,prior_usd=prior,
                         previews=root/arm/f'chunk-{i+1}'/'requests',version=adjudication_citations.VERSION)
                for i in range(chunks)]
        for i,c in enumerate(request_cases):
            features=[x['features'][arm] for x in c['candidates']]
            model=models[i//LIMIT]
            rid=digest(dict(body=model.request_body(features),model=MODEL,region=REGION,version=model.version))
            reused=rid in cache
            if not reused:
                recommendation=model(features)
                path=model.directory/f'{rid}.json'
                receipt=read(path) if path.exists() else {}
                cache[rid]=recommendation,receipt
                if receipt:
                    usage=receipt.get('usage',{})
                    n,m,k=(usage.get(key,0) for key in ('promptTokenCount','candidatesTokenCount','thoughtsTokenCount'))
                    cost=(n*INPUT_USD_PER_MILLION+(m+k)*OUTPUT_USD_PER_MILLION)/1e6
                    receipts[rid]=(arm,rid,receipt.get('response_id'),receipt.get('model_version'),
                                  receipt.get('status'),n,m,k,cost)
            recommendation,receipt=cache[rid]
            chosen=receipt.get('candidate') if recommendation.get('verdict')=='LINK' else None
            if chosen is not None:
                require(type(chosen) is int and 0<=chosen<len(features),'Invalid validated candidate ordinal')
            out.append(dict(case_id=c['case_id'],arm=arm,request_id=rid,cache_hit=reused,
                status=recommendation['status'],verdict=recommendation.get('verdict'),validated_candidate=chosen,
                raw_verdict=receipt.get('raw_verdict'),raw_candidate=receipt.get('raw_candidate'),
                failure=receipt.get('validation_failure'),evidence=recommendation.get('evidence')))
    if not receipts and not submit:
        print(f'{len(cases)} frozen cases, {len(request_cases)} contexts. No Vertex requests.')
        return
    require(all(r[2] is not None for r in receipts.values()) and all(r['raw_verdict'] is not None for r in out),
            'Incomplete model results. Inspect saved statuses without resubmitting completed requests.')
    benchmark.write(root/'model-outcomes.json',out)
    with (root/'vertex-costs.csv').open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['charged_arm','request_id','response_id','model','status','input_tokens','response_tokens',
                         'thinking_tokens','estimated_usd'])
        writer.writerows(receipts.values())
    cost=sum(r[-1] for r in receipts.values())
    benchmark.write(root/'model-cost-summary.json',dict(requests=len(receipts),ai_usd=cost,sql_usd=sql_cost(root),
        temporary_storage_upper_usd=storage,cumulative_estimated_usd=prior+cost,remaining_usd=300-prior-cost))
    print(f'{len(cases)} frozen cases, {len(request_cases)} contexts, {len(receipts)} requests, estimated AI cost ${cost:.8f}.')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--submit',action='store_true')
    args=parser.parse_args()
    propose(args.directory,args.submit)
