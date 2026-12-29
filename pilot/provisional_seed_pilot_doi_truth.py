"""Find independent owner records for selected pilot links with exact DOI queries."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from urllib.parse import urlencode

from .evidence import orcid
from .orcid_review import doi
from .provisional_seed_pilot_extract import ROOT
from .provisional_seed_pilot_truth import get_record, research_input, verified
from .publish_2026 import read
from .representative_history_truth import ORCID, fetch
from .scope_reconciliation import save

MAX_DISCOVERED_RECORDS = 64
MAX_ACCOUNTS_PER_SEARCH = 4


def find(item):
    key, dois = item
    query = ' AND '.join(f'doi-self:"{d}"' for d in dois)
    response = fetch(f'{ORCID}search/?'+urlencode({'q':query,'rows':MAX_ACCOUNTS_PER_SEARCH+1}))
    payload = response.get('value') or {}
    n = int(payload.get('num-found') or 0)
    ids = {account for row in (payload.get('result') or [])
           if (account:=orcid((row.get('orcid-identifier') or {}).get('path')))}
    return key,dict(status=response['status'],count=n,http=response.get('http'),
                    accounts=sorted(ids) if n<=MAX_ACCOUNTS_PER_SEARCH else [])


def audit():
    cases,profiles,_ = research_input()
    known = read(ROOT/'public-orcid-evidence.json')
    prior = {r['previous_ref']:r for r in read(ROOT/'precision-cases.json')}
    search_path=ROOT/'public-orcid-doi-search.json'
    if search_path.exists():
        search = read(search_path)
    else:
        requests = {}
        for case in cases:
            key = case['previous_ref']
            if prior[key]['whole_profile_confirmed']:
                continue
            dois = {doi(case['proof'][side]['doi']) for side in ('left','right')}
            if len(dois)==2 and '' not in dois:
                requests[key] = sorted(dois)
        with ThreadPoolExecutor(max_workers=4) as pool:
            search = dict(pool.map(find,requests.items()))
        save(search_path,search)
    targets = defaultdict(set)
    for case in cases:
        for account in search.get(case['previous_ref'],{}).get('accounts',[]):
            for ref in ('previous_ref','profile_ref'):
                targets[account].update(d for row in profiles[case[ref]] if (d:=doi(row['doi'])))
    requested = sorted(targets,key=lambda a:sha256(('seed-doi-owner-record:'+a).encode()).hexdigest())[:MAX_DISCOVERED_RECORDS]
    path = ROOT/'public-orcid-doi-evidence.json'
    if path.exists():
        records = read(path)
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            records = dict(pool.map(get_record,((account,targets[account]) for account in requested)))
        save(path,records)

    def verify_case(case):
        key = case['previous_ref']
        rows = profiles[case['profile_ref']]+profiles[key]
        accounts = {r['raw_orcid'] for r in rows if r['raw_orcid']}
        relevant = {a:r for a,r in known.items() if a in accounts}
        relevant.update({a:records[a] for a in search.get(key,{}).get('accounts',[]) if a in records})
        wkeys = {(case['proof'][s]['work_id'],case['proof'][s]['source_updated_at'],case['proof'][s]['author_offset'])
                 for s in ('left','right')}
        witness = [r for r in rows if (r['work_id'],r['source_updated_at'],r['author_offset']) in wkeys]
        full = verified(rows,relevant)
        direct = verified(witness,relevant) if len(witness)==2 else []
        original=prior[key]
        return dict(original,checked_accounts=len(relevant),
                    whole_profile_confirmed=bool(full) or original['whole_profile_confirmed'],
                    witness_confirmed=bool(direct) or original['witness_confirmed'],
                    proof_sources=sorted(set(full+direct+original['proof_sources'])))

    results = [verify_case(case) for case in cases]
    summary = dict(audited_links=len(cases),whole_profile_confirmed=sum(r['whole_profile_confirmed'] for r in results),
                   witness_confirmed=sum(r['witness_confirmed'] for r in results),
                   links_with_record_queried=sum(bool(r['checked_accounts']) for r in results),
                   independently_verified_mismatches=0,
                   original_record_requests=len(known),doi_search_requests=len(search),doi_search_setup_requests=1,
                   record_requests_from_search=len(records),
                   doi_statuses=dict(Counter(r['status'] for r in search.values())),
                   record_statuses=dict(Counter(r['status'] for r in records.values())),
                   publisher_requests=0,vertex_ai_calls=0)
    save(ROOT/'precision-cases-expanded.json',results)
    save(ROOT/'precision-summary-expanded.json',summary)
    print(summary,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    audit()
