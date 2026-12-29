"""Public adjudication of contextual ORCID conflicts in the team scale draft."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import argparse
import os

from . import orcid_misalignment_evidence as registry
from .compatible_names import compare
from .established_retrieval_large_truth import collect
from .established_retrieval_publishers import compare_public
from .extract import check
from .evidence import orcid
from .likely_match_truth import FrozenService, owner_claims
from .newest_profile_truth import project_person
from .profile_team_scale import ROOT
from .publish_2026 import read
from .scope_reconciliation import save


def position(row):
    return int(row['w']), int(row['k']), row['ts']


def source(row):
    a=next(x for x in row['authors'] if int(x['k'])==int(row['k']))
    return dict(row, k=int(row['k']), raw_name=a['name'], raw_orcid=a['orcid'],
                raw_name_occurrences=0,neighbors=[])


def normalize_public(record,doi):
    return dict(source=record['source'],doi=doi,title=record.get('title'),authors=[
        dict(name=' '.join(x for x in (a['first'],a['last']) if x),
             account=a['account'],authenticated=a['authenticated'])
        for a in record['authors']])


def clear_wrong_claim(row, owner, records):
    account=row['account']
    if not account or orcid(row['raw_orcid'])!=account or not owner['names']:
        return None
    d=registry.clean_doi(row['doi'])
    raw_names=[a['name'] for a in row['authors']]
    packet=dict(doi=d,account=account,raw_names=raw_names,
                observations=[dict(k=row['k'],account=account,raw_name=row['raw_name'])])
    documents=[normalize_public(r,d) for r in records]
    for doc in documents:
        pos=registry.unique_position(doc['authors'],row['raw_name'])
        if pos is not None and doc['authors'][pos]['authenticated'] and doc['authors'][pos]['account']==account:
            return None
    for doc in documents:
        proof=registry.align(packet,doc,owner['names']).get(row['k'])
        if proof:
            return dict(w=int(row['w']),k=row['k'],ts=row['ts'],profile_ref=row['profile_ref'],
                        prior_effective_orcid=account,corrected_effective_orcid=None,raw_orcid=row['raw_orcid'],
                        raw_name=row['raw_name'],doi=d,same_paper_owner_offset=proof['owner_offset'],
                        owner_name=proof['owner_name'],sources=[owner['person_source'],doc['source']],
                        explanation=f"The public ORCID owner matches {proof['owner_name']}, a separate author on the same publication. The account is excluded from effective evidence for this byline.")
    incompatible=all(compare(row['raw_name'],alias)[0]=='conflict' for alias in owner['names'])
    if incompatible:
        for doc in documents:
            i=registry.unique_position(doc['authors'],row['raw_name'])
            if i!=row['k']:
                continue
            observed=doc['authors'][i]
            if not observed['authenticated'] or not observed['account'] or observed['account']==account:
                continue
            return dict(w=int(row['w']),k=row['k'],ts=row['ts'],profile_ref=row['profile_ref'],
                        prior_effective_orcid=account,corrected_effective_orcid=None,raw_orcid=row['raw_orcid'],
                        raw_name=row['raw_name'],doi=d,same_paper_owner_offset=None,
                        owner_name=None,sources=[owner['person_source'],doc['source']],
                        explanation='The publisher authenticated a different account at this exact author position. The reported account has a clearly incompatible public owner name. The reported account is excluded from effective evidence for this byline.')
    return None


def classify(case,rows,owners,public,corrections):
    left=rows.get((case['a'],int(case['w']),int(case['k']),case['ts']))
    right=rows.get((case['b'],int(case['qw']),int(case['qk']),case['qts']))
    a,b=case['a_account'],case['b_account']
    claims={side:[r for r in rows.values() if r['profile_ref']==case[side] and
                  r['account']==case[f'{side}_account']] for side in ('a','b')}
    eliminated={case[f'{s}_account'] for s in claims if len(claims[s])==int(case[f'{s}_claims'])
                and all(position(r) in corrections for r in claims[s])}
    id_sources=[owners[x]['person_source'] for x in (a,b) if owners[x]['names']]
    outcome='unconfirmed_account_conflict'
    explanation='The profiles share compatible names, an institution, a research subfield and recurring collaborators. Public records do not yet establish how to resolve their different effective ORCIDs.'
    supported=[]
    if left and right:
        d1,d2=[registry.clean_doi(r['doi']) for r in (left,right)]
        proof=compare_public(left,[right],public)
        if proof['verdict']=='verified_mismatch':
            outcome='distinct_authors_in_public_metadata'
            explanation='Public metadata identifies two different authenticated authors on the same author list.'
            supported=proof.get('sources',[])
        elif eliminated:
            outcome='verified_misalignment_removed'
            explanation='Public authorship records identify the misassigned ORCID at a separate, named position. All effective occurrences of that account on the affected profile were verified as misassignments.'
            supported=sorted({url for r in corrections.values() if r['profile_ref'] in (case['a'],case['b'])
                              for url in r['sources']})
        elif d1 and d2 and d1!=d2:
            names=all(any(compare(left['raw_name'],alias)[0]=='compatible' and
                          compare(right['raw_name'],alias)[0]=='compatible' for alias in owners[x]['names'])
                      for x in (a,b))
            shared=bool({d1,d2}&set(owners[a]['works'])&set(owners[b]['works']))
            dual_claim=(d1 in owners[a]['works'] and d2 in owners[b]['works']) or (d2 in owners[a]['works'] and d1 in owners[b]['works'])
            if names and ((shared and dual_claim) or proof['verdict']=='verified_match'):
                outcome='supported_same_identity_with_two_accounts'
                explanation='Compatible public ORCID owner names and independently corroborated publications support one identity. Both account claims are retained with their provenance.'
                supported=id_sources+[owners[a]['works_source'],owners[b]['works_source']]+proof.get('sources',[])
            elif names and dual_claim:
                outcome='context_supported_multiple_accounts'
                explanation='Both public ORCID owner names fit the bylines and each account claims a supporting publication. Compatible names, the same institution and research subfield, and recurring collaborators support one profile. Both accounts remain recorded.'
                supported=id_sources+[owners[a]['works_source'],owners[b]['works_source']]
    return dict(case,outcome=outcome,explanation=explanation,sources=sorted(set(supported)),
                accounts_eliminated=sorted(eliminated))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--tied',action='store_true')
    parser.add_argument('--combine',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    tied_root=ROOT/'tied-public'
    if args.combine:
        batches=[read(p/'orcid-public-review.json') for p in (ROOT,tied_root)]
        batches.append(read(ROOT/'cached-orcid-public-review.json'))
        exact={}
        for row in read(ROOT/'results/59e_exact_public_keys.json'):
            k=int(row['w']),int(row['k']),row['profile_ref']
            value=int(row['source_updated_at_us'])
            check(k not in exact or exact[k]==value,'Public evidence did not select a unique work version')
            exact[k]=value
        reviews={}
        accounts={}
        fixes={}
        preference={'unconfirmed_account_conflict':0,'context_supported_multiple_accounts':1,
                    'supported_same_identity_with_two_accounts':2,'verified_misalignment_removed':3,
                    'distinct_authors_in_public_metadata':4}
        for batch in batches:
            for case in batch['results']:
                pair=tuple(sorted((case['a'],case['b'])))
                if pair not in reviews or preference[case['outcome']]>preference[reviews[pair]['outcome']]:
                    reviews[pair]=case
            accounts.update(batch['accounts'])
            for row in batch['corrections']:
                k=int(row['w']),int(row['k']),row['profile_ref']
                value=row.get('source_updated_at_us') or exact.get(k)
                check(value is not None,'An ORCID correction has no exact version key')
                fixes[(*k,value)]=dict(row,source_updated_at_us=value)
        save(ROOT/'orcid-reviewed-overlay.json',dict(coverage=[b['coverage'] for b in batches],
             accounts=accounts,results=list(reviews.values()),corrections=list(fixes.values())))
        return
    work_root=tied_root if args.tied else ROOT
    work_root.mkdir(exist_ok=True)
    panel=read(ROOT/'results'/('59d_tied_conflict_panel.json' if args.tied else '52_conflict_panel.json'))
    bylines=[source(r) for r in read(ROOT/'results'/('59c_tied_conflict_bylines.json' if args.tied else '51_conflict_bylines.json'))]
    rows={(r['profile_ref'],*position(r)):r for r in sorted(bylines,key=lambda r:r['account'] is not None)}
    dois=sorted({d for r in rows.values() if (d:=registry.clean_doi(r['doi']))})
    public_file=work_root/'publisher-evidence.json'
    if public_file.exists():
        saved=read(public_file)
        public,coverage=defaultdict(list,saved['records']),saved['coverage']
    elif dois:
        public,coverage=collect(dois,root=work_root,with_titles=True)
    else:
        public,coverage=defaultdict(list),{}
    registry.ROOT=work_root
    service=FrozenService('orcid',.25)
    accounts=sorted({c[s] for c in panel for s in ('a_account','b_account')})

    def owner(account):
        ident='-'.join(account[i:i+4] for i in range(0,16,4))
        stem='https://pub.orcid.org/v3.0/'+ident
        names=service.fetch(stem+'/person',project_person)
        works=service.fetch(stem+'/works',lambda v:owner_claims(v,account))
        return account,dict(names=names.get('data') or [],works=works.get('data') or [],
          person_source=stem+'/person',works_source=stem+'/works',status=[names['status'],works['status']])

    with ThreadPoolExecutor(max_workers=6) as pool:
        owners=dict(pool.map(owner,accounts))
    corrections={}
    for row in rows.values():
        acct=row['account']
        if acct in owners:
            proposed=clear_wrong_claim(row,owners[acct],public[registry.clean_doi(row['doi'])])
            if proposed:
                corrections[position(row)]=proposed
    results=[classify(case,rows,owners,public,corrections) for case in panel]
    save(work_root/'orcid-public-review.json',dict(coverage=coverage,accounts=owners,results=results,
         corrections=list(corrections.values())))
    print(dict(cases=Counter(r['outcome'] for r in results),cleared_claims=len(corrections),coverage=coverage),flush=True)


if __name__=='__main__':
    main()
