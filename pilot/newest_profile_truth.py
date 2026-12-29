"""Independently check proposed pilot pairs against public DOI and ORCID metadata."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import os
from urllib.parse import urlencode

from . import orcid_misalignment_evidence as service
from .compatible_names import compare
from .newest_profile_pilot import ROOT
from .publish_2026 import read
from .representative_history_truth import owner_works, pmc_group
from .scope_reconciliation import save


def project_person(body):
    name=body.get('name') or {}
    primary=' '.join((name.get(k) or {}).get('value','') for k in ('given-names','family-name')).strip()
    aliases=[v['content'] for v in (body.get('other-names') or {}).get('other-name',[]) if v.get('content')]
    return [s for s in [primary,*aliases] if s]


def distinct_positions(public,row,d):
    aligned=[]
    name=row['raw_name']
    for record in public.get(d,[]):
        authors=record['authors']
        matches=[a for a in authors if compare(name,' '.join(x for x in (a.get('first'),a.get('last')) if x))[0]=='compatible']
        if len(matches)!=1:
            continue
        a=matches[0]
        if a['account'] and sum(x['account']==a['account'] for x in authors)>1:
            continue
        aligned.append(dict(a,source=record['source']))
    return aligned


def classify(a,b,public,owners,people):
    left,right=map(service.clean_doi,(a['doi'],b['doi']))
    evidence=[distinct_positions(public,a,left),distinct_positions(public,b,right)]
    if not left or not right or left==right or not all(evidence):
        return dict(verdict='unverified',reason='missing_unique_public_author_position')
    urls=sorted({x['source'] for rows in evidence for x in rows})
    observed=[{x['account'] for x in rows if x['account']} for rows in evidence]
    authenticated=[{x['account'] for x in rows if x['account'] and x['authenticated']} for rows in evidence]
    if any(len(ids)>1 for ids in observed):
        return dict(verdict='unverified',reason='conflicting_public_author_positions',sources=urls)
    if authenticated[0] and authenticated[1] and authenticated[0]!=authenticated[1]:
        return dict(verdict='unverified',reason='different_authenticated_accounts_require_adjudication',sources=urls)
    if authenticated[0] & authenticated[1]:
        return dict(verdict='verified_match',reason='same_authenticated_orcid_at_two_distinct_doi_positions',sources=urls)
    contacts=[{c for x in rows for c in x.get('unique_contacts',[])} for rows in evidence]
    if contacts[0] & contacts[1] and len(observed[0]|observed[1])<=1:
        return dict(verdict='verified_match',reason='same_unique_public_author_contact_on_two_papers',sources=urls)
    declared={r['account'] for r in (a,b) if r['account']}
    for account in set.union(*observed) | declared:
        person=people.get(account,{}).get('data') or []
        owner=owners.get(account,{})
        works=set(owner.get('works',[]))
        agrees=lambda row:any(compare(row['raw_name'],alias)[0]=='compatible' for alias in person)
        if (all(agrees(r) for r in (a,b)) and set.union(*observed) <= {account}
                and (left in works or account in authenticated[0])
                and (right in works or account in authenticated[1])):
            return dict(verdict='verified_match',reason='public_owner_or_authenticated_positions_support_both_works',
                        sources=sorted(set(urls+[owner['source'],people[account]['url']])))
    if observed[0] & observed[1]:
        return dict(verdict='unverified',reason='same_public_orcid_without_authentication_or_owner_work_evidence',sources=urls)
    return dict(verdict='unverified',reason='insufficient_independent_identity_evidence',sources=urls)


def main():
    service.ROOT=ROOT
    results=read(ROOT/'decisions.json')
    proposals=[r for r in results if r.get('winner')]
    exact_pairs={r['case_id']:(r['winner']['left'],r['winner']['right']) for r in proposals}
    doi_set={service.clean_doi(row['doi']) for pair in exact_pairs.values() for row in pair}-{None}
    public=defaultdict(list)
    crossref=service.Service('crossref',1.10)
    for ds in service.batches(sorted(doi_set),20):
        url='https://api.crossref.org/works?'+urlencode({'filter':','.join('doi:'+d for d in ds),
                                                        'rows':len(ds),'select':'DOI,author'})
        record=crossref.fetch(url,service.crossref_items)
        for d,item in (record.get('data') or {}).items():
            authors=[dict(first=a['name'],last=None,account=a['account'],authenticated=a['authenticated'])
                     for a in item['authors']]
            public[d].append(dict(source='https://api.crossref.org/works/'+d,authors=authors))
    for ds in service.batches(sorted(doi_set),18):
        record=pmc_group(ds)
        for d,entry in record['found'].items():
            public[d].append(entry)
    relevant={r['account'] for pair in exact_pairs.values() for r in pair if r['account']}
    for pair in exact_pairs.values():
        for r in pair:
            relevant.update(x['account'] for x in distinct_positions(public,r,service.clean_doi(r['doi'])) if x['account'])
    registry=service.Service('orcid',0.20)
    owners={}
    people={}
    # Starts are paced by the ORCID service, and works calls follow each person
    # lookup in the same worker. Four workers keep requests within public limits.
    def account_record(account):
        compact=account.replace('-','')
        formatted='-'.join(compact[i:i+4] for i in range(0,16,4))
        person=registry.fetch('https://pub.orcid.org/v3.0/'+formatted+'/person',project_person)
        return account,person,owner_works(account)[1]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for account,person,works in pool.map(account_record,sorted(relevant)):
            people[account]=person
            owners[account]=works
    save(ROOT/'public-validation-evidence.json',dict(doi_evidence=dict(public),owner_works=owners,people=people))
    findings={case:classify(*pair,public,owners,people) for case,pair in exact_pairs.items()}
    save(ROOT/'independent-truth.json',findings)
    print(Counter(r['verdict'] for r in findings.values()),Counter(r['reason'] for r in findings.values()))


if __name__=='__main__':
    os.umask(0o077)
    main()
