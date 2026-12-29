"""Audit a frozen, account-stratified sample of final profile links."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from urllib.parse import quote, urlencode

from . import orcid_misalignment_evidence as service
from .account_index import ROOT
from .newest_profile_truth import classify, distinct_positions, project_person
from .orcid_review import orcid_path
from .publish_2026 import read
from .representative_history_truth import owner_works, pmc_group
from .scope_reconciliation import save

LIMIT = 24


def freeze(decisions):
    entries=[]
    route_count={}
    for d in decisions:
        def key(route):
            return (route['source']!=d['source'], sha256((d['case_id']+route['source']).encode()).hexdigest())
        routes=sorted(d['routes'],key=key)
        route_count[d['case_id']]=len(routes)
        for rank,route in enumerate(routes):
            p=route['provenance']
            entries.append(dict(case_id=d['case_id'],stratum=d['stratum'],route_kind=d['decision'],
                                source=route['source'],target=route['target'],left=p['left'],right=p['right'],
                                rank_in_account=rank))
    # Take one link per proposing account first. Add second and third
    # links across accounts in stable order until the sample is full.
    entries.sort(key=lambda r:(r['rank_in_account'],r['case_id']))
    return dict(sample=entries[:LIMIT],population_size=sum(route_count.values()))


def main():
    service.ROOT=ROOT
    panel=freeze(read(ROOT/'decisions.json'))
    save(ROOT/'validation-panel.json',panel)
    selected=panel['sample']
    public=defaultdict(list)
    crossref=service.Service('crossref',1.10)
    dois=sorted({d for item in selected for side in ('left','right') if (d:=service.clean_doi(item[side]['doi']))})
    for ds in service.batches(dois,20):
        url='https://api.crossref.org/works?'+urlencode({'filter':','.join('doi:'+d for d in ds),
                                                        'rows':len(ds),'select':'DOI,author'})
        result=crossref.fetch(url,service.crossref_items)
        for d,item in (result.get('data') or {}).items():
            authors=[dict(first=a['name'],last=None,account=a['account'],authenticated=a['authenticated'])
                     for a in item['authors']]
            public[d].append(dict(source='https://api.crossref.org/works/'+quote(d,safe='/'),authors=authors))
    for ds in service.batches(dois,18):
        for d,entry in pmc_group(ds)['found'].items():
            public[d].append(entry)
    registry=service.Service('orcid',0.20)
    accounts={r[side]['account'] for r in selected for side in ('left','right') if r[side]['account']}
    for r in selected:
        for side in ('left','right'):
            row=r[side]
            accounts.update(x['account'] for x in distinct_positions(public,row,service.clean_doi(row['doi'])) if x['account'])

    def account_record(account):
        person=registry.fetch(f'https://pub.orcid.org/v3.0/{orcid_path(account)}/person',project_person)
        return account,person,owner_works(account)[1]

    people,owners={},{}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for account,person,works in pool.map(account_record,sorted(accounts)):
            people[account],owners[account]=person,works
    save(ROOT/'public-evidence.json',dict(doi_evidence=dict(public),owner_works=owners,people=people))
    findings={}
    for item in selected:
        a,b=item['left'],item['right']
        outcome=classify(a,b,public,owners,people)
        findings[item['source']]=dict(outcome,dois=[service.clean_doi(a['doi']),service.clean_doi(b['doi'])])
    save(ROOT/'automated-adjudication.json',findings)
    print(Counter(r['verdict'] for r in findings.values()),Counter(r['reason'] for r in findings.values()))


if __name__=='__main__':
    os.umask(0o077)
    main()
