"""Public, exact-position identity checks for the frozen history validation panel."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import adjudication_benchmark as benchmark
from .authorship_review_cases import read
from .evidence import norm, orcid, require
from .missing_orcid_delta_audit import aligned_author
from .orcid_review import doi, orcid_path

PMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'
CROSSREF = 'https://api.crossref.org/works/'
ORCID = 'https://pub.orcid.org/v3.0/'
CONTACT = re.compile(r'[\w.+-]+@[\w.-]+\.[A-Z]{2,}',re.I)
MAX_WORKS = 192
MAX_ACCOUNTS = 64
FINISHED = {'ok','not_found'}


def fetch(url):
    try:
        with urlopen(Request(url,headers={'Accept':'application/json'}),timeout=12) as res:
            return dict(status='ok',value=json.load(res))
    except Exception as error:
        return dict(status='not_found' if getattr(error,'code',None)==404 else 'unavailable',
                    error=type(error).__name__,http=getattr(error,'code',None))


def contacts(affiliations):
    return sorted({sha256(norm(token).strip('.,;').encode()).hexdigest()
                   for a in affiliations for token in CONTACT.findall(a) })


def pmc_group(dois):
    url = PMC+'?'+urlencode({'query':' OR '.join(f'DOI:"{d}"' for d in dois),
                              'resultType':'core','format':'json','pageSize':'35'})
    result=fetch(url)
    found={}
    for hit in result.get('value',{}).get('resultList',{}).get('result',[]):
        d=doi(hit.get('doi'))
        if d not in dois or d in found:
            continue
        authors=[]
        for a in hit.get('authorList',{}).get('author',[]):
            aff = [x['affiliation'] for x in a.get('authorAffiliationDetailsList',{}).get('authorAffiliation',[])
                   if x.get('affiliation')]
            authors.append(dict(first=a.get('firstName'),last=a.get('lastName'),
                account=orcid((a.get('authorId') or {}).get('value')),
                authenticated=False,unique_contacts=contacts(aff)))
        counts=Counter(c for a in authors for c in a['unique_contacts'])
        for a in authors:
            a['unique_contacts']=[c for c in a['unique_contacts'] if counts[c]==1]
        source='https://pubmed.ncbi.nlm.nih.gov/'+str(hit['pmid'])+'/' if hit.get('pmid') else 'https://doi.org/'+d
        found[d]=dict(status='ok',authors=authors,source=source)
    return dict(url=url,status=result['status'],dois=list(dois),found=found)


def crossref_work(d):
    url=CROSSREF+d
    result=fetch(url)
    message=result.get('value',{}).get('message',{})
    authors=[dict(first=a.get('given'),last=a.get('family'),account=orcid(a.get('ORCID')),
                  authenticated=a.get('authenticated-orcid') is True,unique_contacts=[])
             for a in message.get('author',[])] if doi(message.get('DOI'))==d else []
    return d,dict(status=result['status'],authors=authors,source=url,http=result.get('http'))


def owner_works(account):
    url=ORCID+orcid_path(account)+'/works'
    result=fetch(url)
    claims=set()
    for group in result.get('value',{}).get('group',[]):
        for work in group.get('work-summary',[]):
            source=work.get('source') or {}
            origin=(source.get('assertion-origin-orcid') or {}).get('path')
            reporter=(source.get('source-orcid') or {}).get('path')
            if orcid(origin or reporter)!=account:
                continue
            for item in (work.get('external-ids') or {}).get('external-id',[]):
                if item['external-id-type']=='doi' and item['external-id-relationship']=='self':
                    claims.add(doi(item['external-id-value']))
    return account,dict(status=result['status'],works=sorted(x for x in claims if x),source=url,http=result.get('http'))


def selected_pairs(cases):
    return [dict(case_id=c['case_id'],ordinal=i,target=c['target'],candidate_account=p['profile_account'],
                 peers=p['peers'][:2])
            for c in cases for i,p in enumerate(c['candidates'])]


def at_position(row, public):
    aligned=[]
    for record in public.get(doi(row['doi']),[]):
        a=aligned_author(record.get('authors',[]),row,'first','last')
        if a is not None:
            aligned.append(dict(a,source=record['source']))
    return aligned


def classify(pair,public,accounts):
    focal = at_position(pair['target'],public)
    target_doi = doi(pair['target']['doi'])
    candidate=pair['candidate_account']
    focal_accounts={x['account'] for x in focal if x['account']}
    peer_notes = [(row,at_position(row,public)) for row in pair['peers']]
    urls=sorted({x['source'] for x in focal})
    if len(focal_accounts)>1:
        return dict(verdict='unverified',reason='conflicting_publisher_account_reports',sources=urls)
    for row, witnesses in peer_notes:
        peer_doi = doi(row['doi'])
        urls=sorted({*urls,*(a['source'] for a in witnesses)})
        if {c for a in focal for c in a['unique_contacts']} & {c for a in witnesses for c in a['unique_contacts']}:
            if all(compare_account in (None,candidate) for compare_account in focal_accounts) or candidate is None:
                return dict(verdict='verified_match',reason='same_unique_author_specific_contact',sources=urls)
        if candidate and focal_accounts=={candidate} and any(a['account']==candidate for a in witnesses):
            owner=accounts.get(candidate,{})
            claims=set(owner.get('works',[]))
            direct_focal=any(a['account']==candidate and a['authenticated'] for a in focal) or target_doi in claims
            direct_peer=any(a['account']==candidate and a['authenticated'] for a in witnesses) or peer_doi in claims
            if direct_focal and direct_peer:
                return dict(verdict='verified_match',reason='position_aligned_owner_or_authenticated_works',
                            sources=sorted({*urls,*([owner['source']] if owner else [])}))
    if candidate and focal_accounts=={candidate}:
        for row, witnesses in peer_notes:
            peer_accounts={a['account'] for a in witnesses if a['account']}
            if peer_accounts=={candidate}:
                return dict(verdict='publisher_supported_match',reason='same_publisher_account_at_exact_positions',
                            sources=sorted({*urls,*(a['source'] for a in witnesses)}))
    reason='no_independent_binding'
    if focal_accounts and candidate and candidate not in focal_accounts:
        reason='different_publisher_account_identity_unconfirmed'
    elif not focal:
        reason='no_aligned_public_target_byline'
    return dict(verdict='unverified',reason=reason,sources=urls)


def weighted(rows,predicate):
    return sum(c['weight'] for c in rows if predicate(c))


def collect(root,pairs):
    needed=sorted({d for p in pairs for r in [p['target'],*p['peers']] if (d:=doi(r['doi']))})
    accounts=sorted({p['candidate_account'] for p in pairs if p['candidate_account']})
    require(len(needed)<=MAX_WORKS and len(accounts)<=MAX_ACCOUNTS,'Public audit envelope exceeded')
    receipt=root/'public-evidence.json'
    if not receipt.exists():
        with ThreadPoolExecutor(max_workers=4) as pool:
            pmc=list(pool.map(pmc_group,[needed[i:i+10] for i in range(0,len(needed),10)]))
        with ThreadPoolExecutor(max_workers=3) as pool:
            publisher=dict(pool.map(crossref_work,needed))
        with ThreadPoolExecutor(max_workers=4) as pool:
            owner=dict(pool.map(owner_works,accounts))
        benchmark.write(receipt,dict(pmc=pmc,crossref=publisher,owner=owner))
    print(f'Public source receipts saved for {len(needed)} distinct works and {len(accounts)} candidate accounts.',flush=True)


def audit(root):
    cases=read(root/'frozen-panel.json')
    outcomes=read(root/'model-outcomes.json')
    pairs=selected_pairs(cases)
    require(pairs,'No public identity checks to perform')
    receipt=root/'public-evidence.json'
    docs=read(receipt)
    public={d:[value] for d,value in docs['crossref'].items()}
    for batch in docs['pmc']:
        for d,r in batch['found'].items():
            public[d].append(r)
    labels=[]
    for p in pairs:
        labels.append(dict(case_id=p['case_id'],ordinal=p['ordinal'],**classify(p,public,docs['owner'])))
    benchmark.write(root/'independent-labels.json',labels)
    label={(x['case_id'],x['ordinal']):x['verdict'] for x in labels}
    runs={(r['case_id'],r['arm']):r for r in outcomes}
    populations={}
    for c in cases:
        populations[tuple(c['stratum'])]=dict(sample=0,population=c['population'])
    for c in cases:
        populations[tuple(c['stratum'])]['sample']+=1
    sections={}
    for name,pool in (
        ('all_eligible_positions',cases),
        ('unresolved_workload',[c for c in cases if c['lifecycle']=='unresolved']),
        ('unresolved_missing_orcid',[c for c in cases if c['lifecycle']=='unresolved' and not c['has_orcid']]),
        ('unresolved_valid_orcid',[c for c in cases if c['lifecycle']=='unresolved' and c['has_orcid']]),
        ('grouped_holdout',[c for c in cases if c['lifecycle']=='grouped']),
    ):
        total=sum(c['weight'] for c in pool)
        section=dict(sampled=len(pool),weighted_population=total,
                     sampled_with_model_context=sum(bool(c['candidates']) for c in pool),
                     verified_candidate_opportunities=sum(any(label.get((c['case_id'],j))=='verified_match'
                         for j in range(len(c['candidates']))) for c in pool),
                     publisher_supported_candidate_opportunities=sum(any(label.get((c['case_id'],j)) in
                         ('verified_match','publisher_supported_match') for j in range(len(c['candidates']))) for c in pool),
                     weighted_model_context_coverage=weighted(pool,lambda c:bool(c['candidates']))/total if total else None,
                     arms={})
        for arm in ('one_peer','richer_history'):
            accepted={}
            for c in pool:
                ordinal=runs.get((c['case_id'],arm),{}).get('validated_candidate')
                if name=='all_eligible_positions' and c['lifecycle']!='unresolved':
                    continue
                if ordinal is not None:
                    accepted[c['case_id']]=label.get((c['case_id'],ordinal),'unverified')
            link_weight=weighted(pool,lambda c:c['case_id'] in accepted)
            known_weight=weighted(pool,lambda c:accepted.get(c['case_id']) in ('verified_match','verified_mismatch'))
            positive_weight=weighted(pool,lambda c:accepted.get(c['case_id'])=='verified_match')
            negative_weight=known_weight-positive_weight
            section['arms'][arm]=dict(accepted=len(accepted),labels=dict(Counter(accepted.values())),
                weighted_link_coverage=link_weight/total if total else None,
                known_weighted_link_precision=positive_weight/known_weight if known_weight else None,
                weighted_precision_bounds=[positive_weight/link_weight,1-negative_weight/link_weight] if link_weight else None,
                publisher_supported_links=sum(v in ('verified_match','publisher_supported_match') for v in accepted.values()))
        sections[name]=section
    summary=dict(sections=sections,strata=[dict(era=k[0],has_orcid=k[1],lifecycle=k[2],**v)
                   for k,v in sorted(populations.items())],
                 validation_requests=dict(crossref=len(docs['crossref']),europe_pmc=len(docs['pmc']),orcid=len(docs['owner'])),
                 independent_checks=dict(Counter(r['verdict'] for r in labels)),
                 costs=read(root/'model-cost-summary.json'))
    benchmark.write(root/'validation-summary.json',summary)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--public-check',action='store_true')
    args=parser.parse_args()
    if args.public_check:
        collect(args.directory,selected_pairs(read(args.directory/'frozen-panel.json')))
    else:
        audit(args.directory)
