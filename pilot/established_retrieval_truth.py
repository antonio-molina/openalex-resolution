"""Verify current pilot proposals with exact saved labels and public ORCID claims."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

from . import orcid_misalignment_evidence as registry
from .compatible_names import compare
from .established_retrieval import ROOT
from .evidence import orcid
from .likely_match_truth import FrozenService, owner_claims, pair_key, saved_key
from .newest_profile_truth import project_person
from .profile_equilibrium import ROOT as REVIEW
from .publish_2026 import read
from .scope_reconciliation import save


def position(row):
    return int(row['w']), int(row['k']), row['ts']


def inputs(root=ROOT):
    import json
    def load(stage):
        return [json.loads(row['payload']) for row in read(root/'results'/f'{stage}.json')]
    return load('27summary_cases'), {position(row): row for row in load('26review')}


def paper_checks(case, evidence):
    if case['result'] == 'unchanged_already_established':
        witnesses = [case['control_witness']]
    else:
        witnesses = case['best']['witnesses']
    return [evidence[position(w)] for w in witnesses if w and position(w) in evidence]


def public_confirmation(service, incoming, peers, accounts):
    left = registry.clean_doi(incoming['doi'])
    rights = {registry.clean_doi(p['doi']): p for p in peers}
    rights.pop(None, None)
    rights.pop(left, None)
    if not left or not rights:
        return dict(verdict='unverified', reason='distinct_doi_pair_unavailable')
    statuses = set()

    def owner_check(account):
        path = '-'.join(account[i:i+4] for i in range(0, 16, 4))
        base = 'https://pub.orcid.org/v3.0/' + path
        person = service.fetch(base + '/person', project_person)
        statuses.add(person['status'])
        names = person.get('data') or []
        if not any(compare(incoming['raw_name'], n)[0] == 'compatible' for n in names):
            return None
        works = service.fetch(base + '/works', lambda body: owner_claims(body, account))
        statuses.add(works['status'])
        claimed = set(works.get('data') or ())
        for other in sorted(rights.keys() & claimed):
            if left in claimed and any(compare(rights[other]['raw_name'], n)[0] == 'compatible' for n in names):
                return dict(verdict='verified_match', reason='public_orcid_owner_claimed_both_distinct_dois',
                            sources=[person['url'],works['url']], right=position(rights[other]))
        return None

    for account in sorted(accounts):
        if result := owner_check(account):
            return result
    for other in list(rights)[:2]:
        query = ' AND '.join(f'doi-self:"{d}"' for d in sorted((left, other)))
        url = 'https://pub.orcid.org/v3.0/expanded-search/?' + urlencode(dict(q=query, rows=8))
        hit = service.fetch(url, registry.expanded_owners)
        statuses.add(hit['status'])
        for account, names in sorted((hit.get('data') or {}).items()):
            if account not in accounts and any(compare(incoming['raw_name'], n)[0]=='compatible' for n in names):
                if result := owner_check(account):
                    return result
    return dict(verdict='unverified', reason='public_orcid_relationship_unconfirmed', service_status=sorted(statuses))


def main(public):
    cases,evidence = inputs()
    labels = {frozenset((saved_key(r['left']),saved_key(r['right']))):r
              for r in read(REVIEW/'quality-audit/decisions.json')}
    registry.ROOT = ROOT
    service = FrozenService('orcid', .25) if public else None

    def verify(case):
        pk = position(case)
        incoming = evidence.get(pk)
        peers = paper_checks(case, evidence)
        if not incoming or not peers:
            return dict(key=pk, verdict='unverified', reason='raw_witness_missing')
        for peer in peers:
            label = labels.get(frozenset((pair_key(incoming),pair_key(peer))))
            if label and label['verdict'] in ('verified_match','verified_mismatch'):
                return dict(key=pk, verdict=label['verdict'], reason='saved_independent_exact_position_pair',
                            sources=[label['source']], right=position(peer))
        if not service:
            return dict(key=pk, verdict='unverified', reason='public_validation_unavailable')
        accounts = {orcid(r) for r in (case['account'], (case['profile'] or {}).get('account'),
                                       incoming['raw_orcid'],*(p['raw_orcid'] for p in peers))} - {None}
        return dict(key=pk, **public_confirmation(service, incoming, peers, accounts))

    proposed = [r for r in cases if r['result'] in ('newly_established','unchanged_already_established')]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(verify, proposed))
    save(ROOT/'independent-truth.json', results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cached-labels-only', action='store_true')
    main(not parser.parse_args().cached_labels_only)
