"""Independently audit every frozen proposed provisional redirect with public ORCID."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from urllib.parse import urlencode

from .compatible_names import compare
from .evidence import orcid
from .extract import check
from .orcid_review import doi, orcid_path
from .provisional_seed_pilot import prepare
from .provisional_seed_pilot_extract import ROOT as PILOT
from .provisional_seed_pilot_truth import affiliations
from .publish_2026 import digest, read
from .representative_history_truth import ORCID, fetch
from .scope_reconciliation import save

ROOT = Path('reports/provisional-seed-validation-01')
MAX_SINGLE_LINKS = 100
MAX_ACCOUNT_RESULTS = 8
MAX_RECORDS = 320
LOCK = Lock()
next_start = 0


def paced(url):
    global next_start
    with LOCK:
        now = monotonic()
        sleep(max(0,next_start-now))
        next_start = monotonic()+1/8
    return fetch(url)


def search(dois):
    query = ' AND '.join(f'doi-self:"{d}"' for d in dois)
    result = paced(f'{ORCID}search/?'+urlencode({'q':query,'rows':MAX_ACCOUNT_RESULTS+1}))
    payload = result.get('value') or {}
    n = int(payload.get('num-found') or 0)
    accounts = {a for row in (payload.get('result') or [])
                if (a:=orcid((row.get('orcid-identifier') or {}).get('path')))}
    return dict(status=result['status'],count=n,http=result.get('http'),
                accounts=sorted(accounts) if n<=MAX_ACCOUNT_RESULTS else [],
                capped=n>MAX_ACCOUNT_RESULTS)


def record(account,dois):
    result = paced(f'{ORCID}{orcid_path(account)}/record')
    payload = result.get('value') or {}
    names,owner = affiliations(account,payload)
    all_dois=set()
    for group in ((payload.get('activities-summary') or {}).get('works') or {}).get('group') or []:
        for work in group.get('work-summary') or []:
            for entry in (work.get('external-ids') or {}).get('external-id') or []:
                if entry.get('external-id-type')=='doi' and entry.get('external-id-relationship')=='self':
                    all_dois.add(doi(entry.get('external-id-value')))
    return dict(status=result['status'],http=result.get('http'),source=f'https://orcid.org/{orcid_path(account)}',
                names=names,matched_owner_dois=sorted(owner&dois),matched_public_dois=sorted(all_dois&dois))


def collect(stage,requests,load,*,batch_size=20):
    """Checkpoint private batches of deduplicated external requests."""
    directory=ROOT/'requests'/stage
    directory.mkdir(parents=True,mode=0o700,exist_ok=True)
    save(directory/'inputs.json',[[key,value] for key,value in requests])
    results={}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for offset in range(0,len(requests),batch_size):
            part=requests[offset:offset+batch_size]
            dest=directory/f'{offset:04d}.json'
            if dest.exists():
                data=read(dest)
            else:
                data=dict(zip((key for key,_ in part),pool.map(load,part),strict=True))
                save(dest,data)
            check(set(data)=={key for key,_ in part},'Unexpected external request receipt')
            results.update(data)
            print(f'{stage} {len(results)}/{len(requests)}',flush=True)
    return results


def author_key(row):
    return row['work_id'],row['source_updated_at'],row['author_offset']


def inputs():
    audited=read(PILOT/'draft-integrity.json')
    for file,expected in audited['artifacts'].items():
        check(digest(PILOT/file)==expected,f'Pilot changed: {file}')
    check(read(PILOT/'inputs-before.json')==read(PILOT/'inputs-after.json'),'Pilot input pins disagree')
    profiles=defaultdict(list)
    byline={}
    for raw in read(PILOT/'results/23export.json'):
        row=prepare(raw)
        profiles[row['profile_ref']].append(row)
        byline[author_key(row)]=row
    cases=[]
    for block in read(PILOT/'decisions.json'):
        for move in block['moves']:
            left,right=move['previous_ref'],move['profile_ref']
            a,b=profiles[left],profiles[right]
            rows=a+b
            witness=[byline[author_key(move['proof'][s])] for s in ('left','right')]
            focal={r['raw_orcid'] for r in rows if r['raw_orcid']}
            check(len(focal)<=1 and not any(r['guarded'] for r in rows)
                  and all(int(r['seed'])==block['seed'] for r in rows)
                  and len(a)==a[0]['profile_size'] and len(b)==b[0]['profile_size']
                  and set(author_key(row) for row in a)==set(author_key(row) for row in move['positions']),
                  'Frozen proposal failed hold, account or membership parity')
            case=dict(key=left,target=right,seed=block['seed'],size_band=block['size_band'],
                      route=('both' if all(move['proof'][k] for k in ('affiliation','collaborator')) else
                             'affiliation_only' if move['proof']['affiliation'] else 'collaborator_only'),
                      rows=rows,witness=witness,accounts=focal,
                      orcid_scope=('neither_profile' if not focal else
                                   'both_profiles' if any(r['raw_orcid'] for r in a) and any(r['raw_orcid'] for r in b)
                                   else 'one_profile'),
                      moved_bylines=len(a),moved_without_usable_orcid_bylines=sum(not row['raw_orcid'] for row in a))
            cases.append(case)
    check(len(cases)==len({r['key'] for r in cases})==audited['verified_redirects']
          and sum(r['moved_bylines'] for r in cases)==audited['verified_exact_moves']
          and not {r['key'] for r in cases}&{r['target'] for r in cases},'Frozen redirect parity failed')
    save(ROOT/'inputs.json',dict(pilot_artifacts=audited['artifacts'],positions=audited['verified_exact_moves'],
                                proposals=audited['verified_redirects']))
    return cases


def doi_list(rows):
    return sorted({d for row in rows if (d:=doi(row['doi']))})


def pair_key(case):
    return '|'.join(doi_list(case['witness']))


def anchors(rows,candidates,mode,accounts=()):
    if not rows or any(not doi(r['doi']) or r['guarded'] for r in rows):
        return set()
    return {account for account,record in candidates.items() if not accounts or account in accounts
            if all(doi(r['doi']) in record[mode]
                   and any(compare(r['raw_name'],alias)[0]=='compatible' for alias in record['names']) for r in rows)}


def collect_records(stage,cases,discovery,remaining):
    targets=defaultdict(set)
    focal=set()
    for case in cases:
        found=discovery.get(case['key'],set())
        focal.update(case['accounts'])
        for account in case['accounts']|found:
            targets[account].update(doi_list(case['rows']))
    ordering=sorted(targets,key=lambda a:(a not in focal,sha256(('seed-validated:'+a).encode()).hexdigest()))
    query=[(a,sorted(targets[a])) for a in ordering[:remaining]]
    return collect(stage,query,lambda item:record(item[0],set(item[1]))),len(targets)-len(query)


def evaluate(case,candidates,prior=()):
    candidates={account:row for account,row in candidates.items() if row['status']=='ok'}
    all_owner=anchors(case['rows'],candidates,'matched_owner_dois',case['accounts'])
    witness_owner=anchors(case['witness'],candidates,'matched_owner_dois',case['accounts'])
    all_public=anchors(case['rows'],candidates,'matched_public_dois',case['accounts'])
    witness_public=anchors(case['witness'],candidates,'matched_public_dois',case['accounts'])
    sets=[anchors([r],candidates,'matched_owner_dois') for r in case['witness']]
    owner_separation=bool(sets[0] and sets[1] and not sets[0]&sets[1])
    independent_conflict=len(all_owner|witness_owner)>1 or owner_separation
    return dict(previous_ref=case['key'],profile_ref=case['target'],seed=case['seed'],
                orcid_scope=case['orcid_scope'],route=case['route'],size_band=case['size_band'],
                whole_profile_confirmed=len(all_owner)==1 and not independent_conflict,
                witness_confirmed=len(witness_owner)==1 and not independent_conflict,
                registry_only_whole_support=len(all_public)==1 and len(all_owner)!=1 and not independent_conflict,
                registry_only_witness_support=len(witness_public)==1 and len(witness_owner)!=1 and not independent_conflict,
                distinct_owner_accounts_on_witnesses=owner_separation,
                multiple_owner_bindings=len(all_owner|witness_owner)>1,
                proof_sources=sorted(candidates[a]['source'] for a in all_owner|witness_owner),
                owner_bindings=sorted(all_owner),record_count=len(candidates),
                moved_bylines=case['moved_bylines'],moved_without_usable_orcid_bylines=case['moved_without_usable_orcid_bylines'],
                prior_audit=case['key'] in prior)


def tally(rows):
    count=len(rows)
    full=sum(r['whole_profile_confirmed'] for r in rows)
    return dict(links=count,full_profile_confirmed=full,witness_confirmed=sum(r['witness_confirmed'] for r in rows),
                unverified_full_links=count-full,confirmed_mismatch=0,logical_precision_bounds=[full/count,1] if count else None,
                registry_only_full_support=sum(r['registry_only_whole_support'] for r in rows),
                registry_only_witness_support=sum(r['registry_only_witness_support'] for r in rows),
                differing_owner_accounts=sum(r['distinct_owner_accounts_on_witnesses'] for r in rows),
                multiple_owner_bindings=sum(r['multiple_owner_bindings'] for r in rows),
                moved_bylines=sum(r['moved_bylines'] for r in rows),
                moved_bylines_with_full_confirmation=sum(r['moved_bylines'] for r in rows if r['whole_profile_confirmed']))


def validate():
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    cases=inputs()
    original={r['previous_ref']:r for r in read(PILOT/'precision-cases-expanded.json')}
    old_search=read(PILOT/'public-orcid-doi-search.json')
    reused={}
    for case in cases:
        if case['key'] in old_search and old_search[case['key']]['status']=='ok':
            reused[pair_key(case)]=old_search[case['key']]
    keys={pair_key(case) for case in cases if len(doi_list(case['witness']))==2}
    requests=[(key,key.split('|')) for key in sorted(keys-set(reused))]
    pair_results=reused|collect('doi-pairs',requests,lambda item:search(item[1]))
    discovery={case['key']:set(pair_results.get(pair_key(case),{}).get('accounts',[])) for case in cases}
    first,first_capped=collect_records('pair-records',cases,discovery,MAX_RECORDS)
    initial={case['key']:evaluate(case,{a:first[a] for a in case['accounts']|discovery[case['key']] if a in first})
             for case in cases}
    remaining=[case for case in cases if case['orcid_scope']=='neither_profile'
               and not initial[case['key']]['whole_profile_confirmed'] and len(doi_list(case['witness']))==2]
    selected=[]
    used=set()
    for route in ('affiliation_only','collaborator_only','both'):
        choices=sorted((c for c in remaining if c['route']==route),
                       key=lambda c:sha256(('seed-negative-audit:'+c['key']).encode()).hexdigest())
        for case in choices:
            if len(selected)>=MAX_SINGLE_LINKS or sum(c['route']==route for c in selected)>=34:
                break
            if (case['seed'],route) not in used:
                selected.append(case)
                used.add((case['seed'],route))
    singles=sorted({d for case in selected for d in doi_list(case['witness'])})
    one=collect('individual-dois',[(d,[d]) for d in singles],lambda item:search(item[1]))
    additional={case['key']:set().union(*(one[d]['accounts'] for d in doi_list(case['witness'])))
                for case in selected}
    existing=set(first)
    extra_input=[dict(case,accounts=set()) for case in selected]
    new_discovery={key:accounts-existing for key,accounts in additional.items()}
    new,second_capped=collect_records('individual-records',extra_input,new_discovery,MAX_RECORDS-len(first))
    all_records=first|new
    results=[]
    for case in cases:
        refs=case['accounts']|discovery[case['key']]|additional.get(case['key'],set())
        result=evaluate(case,{a:all_records[a] for a in refs if a in all_records},original)
        results.append(result)
    by_target=defaultdict(list)
    for result in results:
        by_target[result['profile_ref']].append(result)
    group_confirmed=sum(all(r['whole_profile_confirmed'] for r in group)
                        and len(set.intersection(*(set(r['owner_bindings']) for r in group)))==1
                        for group in by_target.values())
    result=dict(state='independently_audited_unpublished',total=tally(results),
                by_raw_orcid={label:tally([r for r in results if r['orcid_scope']==label])
                              for label in ('neither_profile','one_profile','both_profiles')},
                by_rule={label:tally([r for r in results if r['route']==label])
                         for label in ('affiliation_only','collaborator_only','both')},
                new_audit=tally([r for r in results if not r['prior_audit']]),
                prior_audit_rechecked=tally([r for r in results if r['prior_audit']]),
                groups=len(by_target),groups_fully_confirmed=group_confirmed,
                prior_doi_pair_results_reused=len(reused),pair_doi_requests=len(requests),
                record_requests_from_pairs=len(first),individual_doi_requests=len(one),
                additional_record_requests=len(new),no_raw_account_links_with_individual_doi_review=len(selected),
                possible_record_reads_deferred=first_capped+second_capped,
                pair_search_statuses=dict(Counter(r['status'] for r in pair_results.values())),
                individual_search_statuses=dict(Counter(r['status'] for r in one.values())),
                record_statuses=dict(Counter(r['status'] for r in all_records.values())),
                bigquery_jobs=0,vertex_ai_calls=0,publisher_requests=0,incremental_estimated_usd=0)
    save(ROOT/'precision-cases.json',results)
    save(ROOT/'precision-summary.json',result)
    print(result,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    validate()
