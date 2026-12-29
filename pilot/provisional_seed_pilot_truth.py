"""Audit proposed profile links against independently owner-asserted public ORCID works."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os

from .compatible_names import compare
from .evidence import orcid
from .orcid_review import doi, orcid_path
from .provisional_seed_pilot import prepare
from .provisional_seed_pilot_extract import ROOT
from .publish_2026 import read
from .representative_history_truth import ORCID, fetch
from .scope_reconciliation import save

MAX_ACCOUNTS = 64
PER_STRATUM = 5


def proposals():
    strata = defaultdict(list)
    for seed in read(ROOT/'decisions.json'):
        for move in seed['moves']:
            strata[seed['size_band'],seed['has_account']].append(dict(move,seed=seed['seed'],
                                                                   size_band=seed['size_band'],
                                                                   has_account=seed['has_account']))
    cases = []
    for stratum,items in sorted(strata.items()):
        ordered = sorted(items,key=lambda item:sha256(
            ('provisional-independent-review-v1:'+item['previous_ref']).encode()).hexdigest())
        cases.extend(dict(entry, proposal_stratum_count=len(items)) for entry in ordered[:PER_STRATUM])
    return cases


def research_input():
    cases = proposals()
    lookup = defaultdict(list)
    for row in read(ROOT/'results/23export.json'):
        lookup[row['profile_ref']].append(prepare(row))
    targets = defaultdict(set)
    for case in cases:
        rows = lookup[case['profile_ref']]+lookup[case['previous_ref']]
        for account in {r['raw_orcid'] for r in rows if r['raw_orcid']}:
            targets[account].update(d for r in rows if (d:=doi(r['doi'])))
    targets = dict(sorted(targets.items(),key=lambda item:sha256(
        ('provisional-owner-record-v1:'+item[0]).encode()).hexdigest())[:MAX_ACCOUNTS])
    return cases,lookup,targets


def affiliations(account, record):
    """Retain only record names and relevant owner-authored DOI assertions."""
    person = record.get('person',{})
    names = person.get('name') or {}
    def part(key):
        return (names.get(key) or {}).get('value') or ''
    name = ' '.join(filter(None,(part('given-names'),part('family-name'))))
    aliases = {name,part('credit-name')}
    aliases.update(a.get('content') for a in ((person.get('other-names') or {}).get('other-name') or []))
    claims = set()
    for group in ((record.get('activities-summary') or {}).get('works') or {}).get('group') or []:
        for work in group.get('work-summary') or []:
            source = work.get('source') or {}
            origin = (source.get('assertion-origin-orcid') or {}).get('path')
            reporter = (source.get('source-orcid') or {}).get('path')
            if orcid(origin or reporter)!=account:
                continue
            for entry in (work.get('external-ids') or {}).get('external-id') or []:
                if entry.get('external-id-type')=='doi' and entry.get('external-id-relationship')=='self':
                    claims.add(doi(entry.get('external-id-value')))
    return sorted(a for a in aliases if a),claims-{''}


def get_record(item):
    account,targets = item
    url = f'{ORCID}{orcid_path(account)}/record'
    result = fetch(url)
    names,work_claims = affiliations(account,result.get('value') or {})
    return account,dict(status=result['status'],source=f'https://orcid.org/{orcid_path(account)}',
                        names=names,matched_owner_dois=sorted(work_claims&targets),http=result.get('http'))


def verified(rows,raw):
    if not rows or any(not doi(r['doi']) or r['guarded'] for r in rows):
        return []
    accounts = {r['raw_orcid'] for r in rows if r['raw_orcid']}
    result = []
    for account,record in raw.items():
        if accounts and accounts!={account}:
            continue
        if not record['matched_owner_dois']:
            continue
        if all(doi(r['doi']) in record['matched_owner_dois']
               and any(compare(r['raw_name'],alias)[0]=='compatible' for alias in record['names']) for r in rows):
            result.append(record['source'])
    return result if len(result)==1 else []


def audit(collect):
    cases,lookup,targets = research_input()
    path = ROOT/'public-orcid-evidence.json'
    if collect and not path.exists():
        with ThreadPoolExecutor(max_workers=4) as pool:
            records = dict(pool.map(get_record,targets.items()))
        save(path,records)
    records = read(path)
    audit_rows = []
    for case in cases:
        rows = lookup[case['profile_ref']]+lookup[case['previous_ref']]
        account_keys = {r['raw_orcid'] for r in rows if r['raw_orcid']}
        relevant = {account:value for account,value in records.items() if account in account_keys}
        proof = case['proof']
        wkeys = {(proof[side]['work_id'],proof[side]['source_updated_at'],proof[side]['author_offset'])
                 for side in ('left','right')}
        witness = [r for r in rows if (r['work_id'],r['source_updated_at'],r['author_offset']) in wkeys]
        full = verified(rows,relevant)
        direct = verified(witness,relevant) if len(witness)==2 else []
        audit_rows.append(dict(seed=case['seed'],previous_ref=case['previous_ref'],profile_ref=case['profile_ref'],
                               size_band=case['size_band'],has_account=case['has_account'],
                               checked_accounts=len(relevant),whole_profile_confirmed=bool(full),
                               witness_confirmed=bool(direct),proof_sources=sorted(set(full+direct)),
                               independently_verified_mismatch=False))
    statuses = Counter(r['status'] for r in records.values())
    summary = dict(audited_links=len(cases),links_with_record_queried=sum(bool(r['checked_accounts']) for r in audit_rows),
                   whole_profile_confirmed=sum(r['whole_profile_confirmed'] for r in audit_rows),
                   witness_confirmed=sum(r['witness_confirmed'] for r in audit_rows),
                   independently_verified_mismatches=0,public_orcid_requests=sum(statuses.values()),
                   request_statuses=dict(statuses),publisher_requests=0,vertex_ai_calls=0)
    save(ROOT/'precision-cases.json',audit_rows)
    save(ROOT/'precision-summary.json',summary)
    print(summary,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect',action='store_true')
    audit(parser.parse_args().collect)
