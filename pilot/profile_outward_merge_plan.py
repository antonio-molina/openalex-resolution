"""Plan reversible established merges and re-evaluate exact bylines."""
from collections import Counter, defaultdict
from itertools import combinations
import json
import os

from .compatible_names import compare
from .established_retrieval_report import RULES
from .extract import check
from .profile_outward_merges import ROOT
from .publish_2026 import read
from .scope_reconciliation import save

MERGE_RULES = {
    'common_effective_orcid': 'compatible names and the same effective ORCID on separate works',
    'recurring_affiliation_and_related_topics': 'compatible names, recurring affiliation evidence and related research topics on separate works',
    'recurring_distinctive_collaborators_and_related_topics':
        'compatible names, recurring distinctive coauthors and related research topics on separate works',
}


def payload(root,stage):
    return [json.loads(row['payload']) for row in read(root/'results'/f'{stage}.json')]


def key(row):
    return row['w'],row['k'],row['ts']


def same_group(left,right):
    return tuple(sorted((left,right)))


def history_block(refs,history,separations,established_count):
    for a,b in combinations(refs,2):
        if same_group(a,b) in separations:
            return 'verified_separation'
    rows=[row for ref in refs for row in history.get(ref,())]
    if any(not history.get(r) for r in refs):
        return 'incomplete_history'
    for i,ref in enumerate(refs):
        state='grouped' if i<established_count else 'provisional'
        if any(row['profile_state']!=state for row in history[ref]):
            return 'unexpected_profile_state_or_hold'
    accounts={row['account'] for row in rows if row['account']}
    if len(accounts)>1:
        return 'conflicting_effective_orcids'
    if (len({row['w'] for row in rows})!=len(rows) or
        len({row['paper'] for row in rows})!=len(rows) or any(row['paper'] is None for row in rows)):
        return 'overlapping_paper_or_distinct_positions'
    return None


def compatible_histories(provisional,established):
    lhs={r['block'] for r in provisional if r['block']}
    rhs={r['block'] for r in established if r['block']}
    if len(lhs)>16 or len(rhs)>16:
        return False
    verdicts={compare(a,b)[0] for a in lhs for b in rhs}
    return 'conflict' not in verdicts and 'compatible' in verdicts


def complete_groups(pairs,history,separations):
    positive={same_group(p['a'],p['b']):p for p in pairs if p['decision'] in MERGE_RULES}
    def count_support(pair):
        result=positive[pair]
        return max(min(result['left_affiliation_papers'],result['right_affiliation_papers']),
                   min(result['left_collaborator_papers'],result['right_collaborator_papers']))

    ordered=sorted(positive,key=lambda pair:(
        positive[pair]['decision']!='common_effective_orcid',
        not (positive[pair]['left_account'] or positive[pair]['right_account']),
        -count_support(pair),pair))
    neighbors=defaultdict(set)
    for a,b in positive:
        neighbors[a].add(b)
        neighbors[b].add(a)
    claimed=set()
    groups=[]
    for a,b in ordered:
        if a in claimed or b in claimed:
            continue
        group=(a,b)
        if history_block(group,history,separations,len(group)):
            continue
        possible=(neighbors[a]&neighbors[b])-claimed
        while possible:
            eligible={ref for ref in possible if not history_block((*group,ref),history,separations,len(group)+1)}
            if not eligible:
                break
            next_ref=min(eligible,key=lambda ref:(-len(eligible&neighbors[ref]),
                         -sum(count_support(same_group(ref,member)) for member in group),ref))
            group=tuple(sorted((*group,next_ref)))
            possible=eligible & neighbors[next_ref]
        claimed.update(group)
        groups.append(group)
    return sorted(groups),positive


def choose_survivor(group,history):
    return min(group,key=lambda ref:(not any(r['account'] for r in history[ref]),-len(history[ref]),ref))


def plan(root=ROOT):
    pairs=payload(root,'61pairs')
    cohorts={c['source']:c for c in payload(root,'62cohorts')}
    routes=payload(root,'63routes')
    history=defaultdict(list)
    for shard in range(4):
        for row in payload(root,f'64{shard}_members'):
            history[row['ref']].append(row)
    separations={same_group(r['a'],r['b']) for r in read(root/'results/65separations.json')}
    expected={pair for c in cohorts.values() if c['target_count']<=128 for pair in combinations(c['targets'],2)}
    actual={same_group(p['a'],p['b']) for p in pairs}
    check(len(actual)==len(pairs) and actual==expected,'A competing established pair was omitted or duplicated')
    groups,positive=complete_groups(pairs,history,separations)
    survivors={}
    merge_groups=[]
    redirects=[]
    for group in groups:
        winner=choose_survivor(group,history)
        direct_support=[positive[p] for p in combinations(group,2)]
        signals=sorted({MERGE_RULES[p['decision']] for p in direct_support})
        explanation='These established profiles were consolidated based on '+', and '.join(signals)+'.'
        merge_groups.append(dict(survivor=winner,members=list(group),direct_support=direct_support,explanation=explanation))
        for ref in group:
            survivors[ref]=winner
            if ref!=winner:
                redirects.append(dict(previous_ref=ref,profile_ref=winner,explanation=explanation))
    lookup={g['survivor']:g for g in merge_groups}
    byline_routes=defaultdict(list)
    for route in routes:
        byline_routes[key(route)].append(route)
    # Reserve the complete source group for each possible attachment so two
    # incoming proposals cannot independently introduce a conflicting paper.
    pending=defaultdict(list)
    decisions=[]
    for pk,edges in sorted(byline_routes.items()):
        source=edges[0]['source']
        check(all(r['source']==source for r in edges),'Incoming position has multiple source references')
        candidates=sorted({r['target'] for r in edges})
        destinations={survivors.get(ref,ref) for ref in candidates}
        direct=[r for r in edges if r['direct']]
        context=cohorts[source]
        verdict='remaining_competing_profiles'
        target=None
        clear_conflicts={'verified_separation','conflicting_effective_orcids','overlapping_paper_or_distinct_positions'}
        competing_blockers={}
        viable=set(destinations)
        if context['target_count']>128:
            verdict='candidate_group_bound'
        else:
            for ref in destinations:
                members=lookup[ref]['members'] if ref in lookup else (ref,)
                reason=history_block((*members,source),history,separations,len(members))
                if reason in clear_conflicts:
                    competing_blockers[ref]=reason
                    viable.remove(ref)
            if not viable:
                verdict='all_established_candidates_conflict'
            elif len(viable)==1 and (winner:=next(iter(viable))) in lookup and any(
                survivors.get(r['target'],r['target'])==winner for r in direct
            ):
                members=lookup[winner]['members']
                target=winner
                verdict=history_block((*members,source),history,separations,len(members))
                if not verdict and not all(compatible_histories(history[source],history[r]) for r in members):
                    verdict='incompatible_or_unconfirmed_incoming_history'
                if not verdict:
                    verdict='attach_after_established_merge'
        for r in edges:
            if r.get('prior_outcome')!=edges[0].get('prior_outcome'):
                raise RuntimeError('Conflicting baseline decision for exact byline')
        witness_routes=[r for r in direct if target is None or survivors.get(r['target'],r['target'])==target]
        chosen=min(witness_routes,key=lambda r:(r.get('attachment_rule')!='same_effective_orcid',r['target'])) if witness_routes else None
        case=dict(w=pk[0],k=pk[1],ts=pk[2],source=source,doi=edges[0]['doi'],name=edges[0]['block'],account=edges[0]['account'],
                  candidates=candidates,
                  candidate_survivors=sorted(destinations),viable_survivors=sorted(viable),candidate_blockers=competing_blockers,
                  target=target,outcome=verdict,
                  prior_outcome=edges[0]['prior_outcome'],prior_target=edges[0]['prior_target'],
                  attachment_rule=chosen.get('attachment_rule') if chosen else None,
                  attachment_witnesses=chosen.get('attachment_witnesses') if chosen else None)
        decisions.append(case)
        if verdict=='attach_after_established_merge':
            pending[winner].append(case)
    for winner,cases in pending.items():
        members=lookup[winner]['members']
        sources=sorted({c['source'] for c in cases})
        losers=set()
        for a,b in combinations(sources,2):
            if (history_block((*members,a,b),history,separations,len(members)) or
                not compatible_histories(history[a],history[b])):
                losers.update((a,b))
        for case in cases:
            if case['source'] in losers:
                case['outcome']='competing_incoming_group_conflict'
                continue
            attachment=RULES.get(case['attachment_rule'],
                                 'The incoming byline has a supported direct match to the resulting profile.')
            case['explanation']=lookup[winner]['explanation']+' '+attachment
    attached=[c for c in decisions if c['outcome']=='attach_after_established_merge']
    check(len({key(r) for r in attached})==len(attached),'Duplicate byline in proposed attachment overlay')
    check(not ({r['previous_ref'] for r in redirects}&{r['profile_ref'] for r in redirects}),
          'Resulting profile redirects are chained')
    check(all(set(g['members'])<=set(history) for g in merge_groups),'Unsupported profile membership')
    summary=dict(competing_sources=len(cohorts),distinct_pairs=len(pairs),pair_outcomes=dict(Counter(p['decision'] for p in pairs)),
         proposed_merge_groups=len(merge_groups),established_references_retired=len(redirects),
         established_bylines_in_retired_profiles=sum(len(history[r['previous_ref']]) for r in redirects),
         competing_bylines=len(decisions),appended_bylines=len(attached),
         appended_previously_unplaced=sum(r['prior_outcome']!='newly_established' for r in attached),
         byline_outcomes=dict(Counter(r['outcome'] for r in decisions)),
         oversized_sources=sum(c['target_count']>128 for c in cohorts.values()),published=False,ai_calls=0)
    moved=[dict(w=row['w'],k=row['k'],ts=row['ts'],previous_ref=r['previous_ref'],
                profile_ref=r['profile_ref'],explanation=r['explanation'])
           for r in redirects for row in history[r['previous_ref']]]
    overlay=moved+[dict(w=r['w'],k=r['k'],ts=r['ts'],previous_ref=r['source'],
                       profile_ref=r['target'],explanation=r['explanation']) for r in attached]
    check(len({key(r) for r in overlay})==len(overlay) and all(r['explanation'] for r in overlay),
          'The proposed overlay contains multiple or unexplained decisions for an exact byline')
    save(root/'draft-position-overlay.json',overlay)
    save(root/'profile-merge-decisions.json',pairs)
    save(root/'draft-profile-redirects.json',redirects)
    save(root/'draft-merge-groups.json',merge_groups)
    save(root/'incoming-bylines.json',decisions)
    save(root/'draft-attachments.json',attached)
    save(root/'summary.json',summary)
    return summary


if __name__=='__main__':
    os.umask(0o077)
    print(plan(),flush=True)
