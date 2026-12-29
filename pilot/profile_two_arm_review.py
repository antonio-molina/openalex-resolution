"""Audit shadow retirements, verify a frozen sample and render the paired review."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import os

from . import orcid_misalignment_evidence as registry
from .compatible_names import compare
from .cross_id_history_validate import wilson
from .established_retrieval_large_truth import collect, ownership
from .established_retrieval_publishers import compare_public
from .extract import RATE, TIB, check
from .likely_match_scale_report import paper
from .likely_match_truth import FrozenService
from .profile_equilibrium import ledger
from .profile_two_arm import ROOT, PUBLISHED, TOTAL
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, item_list, write_report

BLOCKED = {
    'active_identity_hold': 'An active identity hold applies.',
    'explicit_separation': 'A recorded separation applies to these profiles.',
    'conflicting_effective_orcid': 'The complete histories contain conflicting effective ORCIDs.',
    'same_paper_overlap': 'The complete histories contain multiple positions on a single paper.',
    'source_history_outside_singleton_pilot': 'The full source profile contains more than one byline.',
    'large_alias_history': 'The receiving profile has more than 16 distinct observed names.',
    'incompatible_name': 'The exact byline names or a full name in the receiving history conflict.',
    'missing_alias_corroboration': 'The recovered name lacked an independently matching affiliation.',
    'previously_evaluated': 'This pair already appeared in the round 10 evaluated graph.',
    'competing_candidates': 'Multiple candidates had equally strong evidence.',
    'disjoint_pilot': 'This reference also appeared in a stronger proposed move and was excluded from the disjoint batch.',
    'no_candidate': 'The tested retrieval rule supplied no eligible comparison.',
    'feasibility_stopped': 'The earlier-version arm supplied no corroborated richer aliases in feasibility.',
}


def key(row, other=False):
    if other:
        return int(row['qw']), int(row['qk']), row['qts']
    return int(row['w']), int(row['k']), row['ts']


def same_affiliation(a, b):
    return bool({x.casefold().strip() for x in a['affiliations'] if len(x.strip())>=12} &
                {x.casefold().strip() for x in b['affiliations'] if len(x.strip())>=12})


def evaluate(rows, details):
    grouped = defaultdict(list)
    for row in rows:
        lhs, rhs = details[key(row)], details[key(row, True)]
        block = row['blocker']
        if block == 'eligible_for_evidence_check':
            name = row['alias'] or lhs['raw_name']
            if compare(name, rhs['raw_name'])[0] != 'compatible' or any(
                    compare(name, alias)[0] == 'conflict' for alias in row['target_names']):
                block = 'incompatible_name'
            elif row['arm'] == 'alias' and not same_affiliation(lhs, rhs):
                block = 'missing_alias_corroboration'
            elif str(row['prior_graph']).lower() == 'true':
                block = 'previously_evaluated'
            else:
                block = None
        grouped[row['arm'], row['source'], row['target']].append((block, row))
    pairs = []
    for _, occurrences in sorted(grouped.items()):
        valid = [r for block, r in occurrences if block is None]
        best = max(valid or [r for _,r in occurrences], key=lambda r: (int(r['peer_pairs']), key(r, True)))
        winner_reason = next(block for block,r in occurrences if r is best)
        pairs.append(dict(best, blocker=winner_reason, witness_papers=len({r['qpaper'] for r in valid})))
    by_source = defaultdict(list)
    for pair in pairs:
        if not pair['blocker']:
            by_source[pair['source']].append(pair)
    rank = lambda p: (int(p['peer_pairs']),p['witness_papers'])
    proposed = []
    for edges in by_source.values():
        strong = sorted(edges, key=rank, reverse=True)
        for r in strong[1:]:
            r['blocker'] = 'competing_candidates'
        if len(strong)>1 and rank(strong[0])==rank(strong[1]):
            strong[0]['blocker'] = 'competing_candidates'
        else:
            proposed.append(strong[0])
    occupied = set()
    for r in sorted(proposed, key=lambda x: (rank(x), x['source'], x['target']), reverse=True):
        endpoints = {r['source'], r['target']}
        if endpoints & occupied:
            r['blocker'] = 'disjoint_pilot'
        else:
            occupied.update(endpoints)
    return pairs


def sampling(edges):
    def order(row):
        return sha256(f"two-arm-verify:{row['source']}:{row['target']}".encode()).hexdigest()
    return sorted(edges, key=order)[:36]


def verify(edges, details):
    path = ROOT / 'independent-verification.json'
    chosen = sampling(edges)
    if path.exists():
        truth = read(path)
        check([(x['source'], x['target']) for x in truth['comparisons']] ==
              [(x['source'], x['target']) for x in chosen], 'Validation sample changed')
        return truth
    reg = registry.clean_doi
    evidence = [(details[key(row)], details[key(row, True)]) for row in chosen]
    dois = sorted({d for item in evidence for r in item if (d:=reg(r['doi']))})
    public, coverage = collect(dois, root=ROOT, with_titles=True) if dois else (defaultdict(list), dict(requested_dois=0))
    registry.ROOT = ROOT
    service = FrozenService('orcid', .25)
    results = []
    for case,(left,right) in zip(chosen,evidence):
        result = compare_public(left,[right],public)
        if result['verdict'] in ('unverified','publisher_supported_match'):
            owned = ownership(service, dict(account=None, profile=dict(account=case.get('history_target_account'))),
                              left, [right], public)
            result = owned or result
        results.append(dict(result, arm=case['arm'], source=case['source'], target=case['target']))
    packet = dict(coverage=coverage, comparisons=results)
    save(path,packet)
    return packet


def label(row):
    if row['blocker']:
        return BLOCKED[row['blocker']]
    if row['arm']=='team':
        return 'Compatible byline names and two or more established collaborators recur on separate papers.'
    return 'An earlier version supplies an expanded name. A separate paper corroborates the recovered name and affiliation.'


def card(case, left, right, recent, verdict=None):
    if left is None:
        return ''
    name = left.get('raw_name') or left.get('block') or 'Unknown name'
    reason = label(case)
    title = left.get('title') or 'Work W'+str(left['w'])
    heading = ('Proposed merge' if case['blocker'] is None else 'Retained')
    link = paper(left) if 'doi' in left else f'<p>Work W{e(left["w"])}</p>'
    version = f'<p>Position {int(left["k"])+1} · Version {e(left["ts"])}</p>'
    name_note = ' · normalized source name' if left.get('normalized_name') else ''
    incoming = (f'<section><h2>Incoming byline</h2>{link}{version}<p>{e(name+name_note)}</p>'
                f'<p>Raw ORCID · {e(left.get("raw_orcid") or ("Unavailable in this excerpt" if left.get("normalized_name") else "None observed"))}</p>'
                f'<p><code>{e(case["source"])}</code></p>{item_list(left.get("affiliations",[]))}</section>')
    supporting = ''
    if right is not None:
        recent = recent[:5]
        affiliations = sorted({a for r in recent for a in r['affiliations']})
        supporting = (f'<section><h2>Candidate profile</h2><p>{e(right["raw_name"] or "Unknown name")} · '
                      f'{e(case["target_state"])} · {e(case["target_n"])} bylines</p><p><code>{e(case["target"])}</code></p>'
                      f'<p>Effective ORCID · {e(case["history_target_account"] or "None")}</p>'
                      f'<h3>Affiliations on displayed works</h3>{item_list(affiliations)}'
                      '<h3>Up to five recent works</h3><ol>'+''.join(f'<li>{paper(r)}</li>' for r in recent)+'</ol>'
                      f'<h3>Supporting byline</h3>{paper(right)}<p>{e(right["raw_name"])}'
                      + (' · normalized source name' if right.get('normalized_name') else '')
                      + f' · Position {int(right["k"])+1}'
                      f' · Version {e(right["ts"])}</p>{item_list(right["affiliations"])}</section>')
    check_text = ''
    if verdict:
        links = ' '.join(f'<a href="{e(url)}">Public evidence {i}</a>'
                         for i,url in enumerate(verdict.get('sources', []),1) if url.startswith('https://'))
        check_text = (f'<p>Independent verification · {e(verdict["verdict"].replace("_"," "))}</p>'
                      f'<p>{e(verdict["reason"].replace("_"," "))} {links}</p>')
    facts = f'<p>Shared collaborator pairs · {case.get("peer_pairs",0)}. Selected separate supporting papers · {case.get("witness_papers",0)}.</p>' if right else ''
    return (f'<details class="case" data-search="{e((title+" "+name+" "+reason).casefold())}">'
            f'<summary><div><strong>{e(title)}</strong><span>{e(name)}</span></div><div>{heading}</div></summary>'
            f'<div class="card-content">{incoming}{supporting}<section class="evidence"><h2>Decision and evidence</h2>'
            f'<p>{e(reason)}</p>{facts}{check_text}</section></div></details>')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    panel = read(ROOT / 'results/19_panel_out.json')
    feasibility = read(ROOT / 'results/18_feasibility.json')[0]
    results = ROOT / 'results'
    raw_names = {key(r):r['raw_name'] for r in read(results / '36_raw_review_names.json')}
    raw_aff_file = results / '37_raw_review_affiliations.json'
    raw_aff = {key(r):r['affiliations'] for r in read(raw_aff_file)} if raw_aff_file.exists() else {}
    by_key = {}
    for r in read(results / '35_normalized_details.json'):
        doi = r['paper'][2:] if (r['paper'] or '').startswith('d:') else None
        raw_name = raw_names.get(key(r))
        by_key[key(r)] = dict(r, raw_name=raw_name or r['block'], normalized_name=not raw_name,
                              affiliations=raw_aff.get(key(r), []), raw_orcid=None, neighbors=[],
                              title=None, doi=doi)
    first_pass = results / '27_details.json'
    if first_pass.exists():
        by_key.update({key(r):r for r in read(first_pass)})
    detail_rows = sorted(by_key.values(),key=lambda r:(r.get('published') or '',int(r['w'])),reverse=True)
    details = {}
    recent = defaultdict(list)
    for row in detail_rows:
        row['k'] = int(row['k'])
        # Verification requires the same publisher author index. The displayed
        # neighbor excerpt cannot establish uniqueness across the whole paper.
        row['raw_name_occurrences'] = 0
        for n in row['neighbors']:
            n['k'] = int(n['k'])
        details[key(row)] = row
        if row.get('doi') not in {r.get('doi') for r in recent[row['profile_ref']]} or not row.get('doi'):
            recent[row['profile_ref']].append(row)
    shortlisted = read(results / '33_evaluated_full.json')
    check(all(key(r) in details and key(r,True) in details for r in shortlisted), 'Exact evidence missing')
    rows = evaluate(shortlisted, details)
    accepted = [r for r in rows if r['blocker'] is None]
    save(ROOT/'shadow-decisions.json',rows)
    found = verify(accepted, details) if args.verify or args.verify_only else dict(coverage={},comparisons=[])
    if args.verify_only:
        print(Counter(r['verdict'] for r in found['comparisons']), flush=True)
        return
    publishers = ROOT / 'publisher-evidence.json'
    if publishers.exists():
        records = read(publishers)['records']
        for r in details.values():
            titles = [p['title'] for p in records.get(registry.clean_doi(r['doi']),[]) if p.get('title')]
            if not r['title'] and titles:
                r['title'] = titles[0]
    observed = {(r['source'],r['target']):r for r in found['comparisons']}
    seen = Counter(r['verdict'] for r in found['comparisons'])
    known = seen['verified_match']+seen['verified_mismatch']
    counts = Counter(r['blocker'] or 'proposed' for r in rows)
    costs = [r for r in ledger(ROOT) if r['status']=='done']
    analysis = sum(int(r['billed'] or 0) for r in costs)*RATE/TIB
    temp = read(ROOT / 'temporary-storage.json')['one_day_estimated_usd']
    total = analysis+temp
    prior=read(PUBLISHED / 'complete-cost-summary.json')['cumulative_estimated_usd']
    check(total<=TOTAL and prior+total<=200, 'Budget gate exceeded')
    summary = dict(feasibility=feasibility, validated_pair_counts=counts,
       reviewed_sources=len({r['source'] for r in rows}),
       net_profiles_retired_in_shadow=len(accepted), net_profiles_retired_in_production=0,
       shadow_newly_established_bylines=sum(int(r['source_n']) for r in accepted if r['target_state']=='grouped'),
       dispositions_by_arm=dict(Counter(r['arm'] for r in accepted)),
       verified_verdicts=seen, verification_sample=len(found['comparisons']),
       verified_precision=(seen['verified_match']/known if known else None),
       wilson_95=wilson(seen['verified_match'],known) if known else None,
       verified_coverage=(known/len(found['comparisons']) if found['comparisons'] else None),
       net_profiles_per_dollar=len(accepted)/total, verified_retirements_per_dollar=seen['verified_match']/total,
       analysis_estimated_usd=analysis, temporary_storage_estimated_usd=temp, total_estimated_usd=total,
       remaining_pilot_usd=TOTAL-total, cumulative_usd=prior+total, remaining_project_usd=200-prior-total, ai_calls=0)
    save(ROOT/'pilot-summary.json',summary)
    def render(r):
        return card(r, details[key(r)],details[key(r,True)],recent[r['target']],observed.get((r['source'],r['target'])))
    adds = [render(r) for r in accepted[:100]]
    retained = []
    blocked = defaultdict(list)
    for r in rows:
        if r['blocker']:
            blocked[r['blocker']].append(r)
    for why in sorted(blocked):
        retained.extend(render(r) for r in blocked[why][:8])
    for p in panel:
        info=details.get(key(p))
        if not int(p['candidates']) and info:
            blocker = 'feasibility_stopped' if str(p['abbreviated']).lower()=='true' else 'no_candidate'
            retained.append(card(dict(blocker=blocker,source=p['profile_ref']),info,None,[]))
    write_report(ROOT/'profile-additions.html','Proposed additions and profile merges',
                 f'{len(accepted)} net proposed retirements in the shadow pilot. Exact bylines and independently checked outcomes shown where available.',adds)
    write_report(ROOT/'retained-or-rejected.html','Retained profiles and rejected candidates',
                 f'{sum(len(v) for v in blocked.values())} evaluated pairs declined. Feasibility stops and cases with no retrieved candidate are shown separately.',retained[:100])
    print(summary,flush=True)


if __name__=='__main__':
    main()
