"""Screen bounded competing-profile cases using owner-attributed public ORCID works."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

from .evidence import orcid
from .extract import check
from .orcid_review import doi
from .publish_2026 import read
from .representative_history_truth import owner_works
from .scope_reconciliation import save
from .seed_affiliation import ROOT as SEED_REVIEW

ROOT = Path('reports/competing-profile-validation-01')
REJECTED = SEED_REVIEW/'100-rejected/results'
MAX_ACCOUNTS = 32


def inputs():
    cases = read(REJECTED/'selection.json')
    profiles = {p['profile_ref']:p for p in read(REJECTED/'profiles.json')}
    recent = defaultdict(list)
    supporting, incoming = {}, {}
    for work in read(REJECTED/'papers.json'):
        if work['role']=='recent':
            recent[work['profile_ref']].append(work)
        elif work['role']=='supporting':
            supporting[work['case_id'],work['profile_ref']] = work
        else:
            incoming[work['case_id']] = work
    panel = []
    for case in cases:
        candidates = case['candidates']
        if case['reason_code']!='competing_profiles' or int(case['candidate_count'])!=len(candidates):
            continue
        accounts = [orcid(profiles[c['profile_ref']]['orcid']) for c in candidates]
        present = [account for account in accounts if account]
        if len(present)!=1:
            continue
        panel.append(dict(case=case,incoming=incoming[case['case_id']],account=present[0],
                          profiles=[dict(profile=profiles[c['profile_ref']],candidate=c,
                                         works=[supporting[case['case_id'],c['profile_ref']],*recent[c['profile_ref']]])
                                    for c in candidates]))
    return panel


def screened(panel,receipt):
    results = []
    for item in panel:
        claims = set(receipt.get(item['account'],{}).get('works',[]))
        refs = {group['profile']['profile_ref']:sorted({doi(w['doi']) for w in group['works']} & claims)
                for group in item['profiles']}
        incoming = doi(item['incoming']['doi'])
        results.append(dict(case_id=item['case']['case_id'],account=item['account'],claims_by_profile=refs,
                            incoming_doi=incoming,claimed_incoming=bool(incoming and incoming in claims),
                            all_profiles_verified=all(refs.values())))
    return results


def main():
    os.umask(0o077)
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    panel = inputs()
    accounts = sorted({item['account'] for item in panel})
    check(len(accounts)<=MAX_ACCOUNTS,'Public ORCID screen exceeds its capped scope')
    path = ROOT/'public-orcid-works.json'
    if path.exists():
        receipt = read(path)
        check(set(receipt)==set(accounts),'Saved ORCID scope differs from the frozen review screen')
    else:
        with ThreadPoolExecutor(max_workers=8) as pool:
            receipt=dict(pool.map(owner_works,accounts))
        save(path,receipt)
    results = screened(panel,receipt)
    save(ROOT/'truth-screen.json',results)
    print(json.dumps(dict(cases=len(panel),accounts=len(accounts),
                          retrieved=sum(x['status']=='ok' for x in receipt.values()),
                          cross_profile_witnesses=sum(x['all_profiles_verified'] for x in results),
                          full_work_witnesses=sum(x['all_profiles_verified'] and x['claimed_incoming'] for x in results)),
                     indent=2))


if __name__=='__main__':
    main()
