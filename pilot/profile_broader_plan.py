"""Plan pilot merges and exact-byline changes with independent cohort guards."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import gzip
from itertools import combinations
import json

from .compatible_names import compare
from .extract import check
from .likely_match_scale_archive import archive
from .profile_broader import ROOT
from .profile_outward_merge_plan import choose_survivor, complete_groups, compatible_histories, history_block
from .publish_2026 import read
from .scope_reconciliation import save


def payload(stage):
    return [json.loads(row['payload']) for row in read(ROOT/'results'/f'{stage}.json')]


def key(row):
    return int(row['w']),int(row['k']),datetime.fromisoformat(row['ts'].replace('Z','+00:00'))


def position(row):
    stamp=key(row)[2].isoformat().replace('+00:00','Z')
    return dict(w=int(row['w']),k=int(row['k']),ts=stamp)


def peer(evidence):
    return {'w':evidence['pw'],'k':evidence['pk'],'ts':evidence['pts']}


def plausible(edge):
    if edge['account_papers']:
        return 'exact_byline_orcid'
    if (edge['coauthor_papers'] or 0)>=2:
        return 'recurring_distinctive_coauthor'
    if (edge['context_papers'] or 0)>=2 and edge['related_subfield'] and (
        (edge['aff_papers'] or 0)>=2 or edge['coauthor_papers'] and edge['aff_papers']
    ):
        return 'repeated_context_and_related_topics'
    if edge['coauthor_papers'] and edge['aff_papers'] and edge['related_subfield'] and edge['dates_close']:
        return 'distinctive_coauthor_affiliation_and_topic'
    return None


def load_history(*,named=False):
    stages=[('23_history_size','28_history_export_temp','complete-profile-histories')]
    if named:
        stages.append(('35_named_history_size','34_named_history_export_temp','named-profile-histories'))
    history=defaultdict(list)
    epoch=datetime(1970,1,1,tzinfo=timezone.utc)
    for size,transport,label in stages:
        expected=int(read(ROOT/'results'/f'{size}.json')[0]['positions'])
        archive(transport,label,expected,root=ROOT)
        with gzip.open(ROOT/f'{label}.jsonl.gz','rt') as stream:
            for line in stream:
                row=json.loads(line)
                row['w'],row['k']=int(row['w']),int(row['k'])
                row['year']=int(row['year']) if row.get('year') is not None else None
                row['ts']=(epoch+timedelta(microseconds=int(row['source_updated_at_us']))).isoformat()
                history[row['ref']].append(row)
    return history


def pair_signals(rows):
    indexed=defaultdict(dict)
    for row in rows:
        for label in ('topic','subfield'):
            if not row[label]:
                continue
            for kind in ('aff','team'):
                for signal in row[kind]:
                    indexed[kind,label,row[label],signal].setdefault(row['paper'],row)
    return indexed


def plan(*,named=False):
    panel=payload('24_panel')
    refs={row['ref']:row for row in payload('26_refs')}
    routes=payload('25_routes')
    separations={tuple(sorted((r['a'],r['b']))) for r in read(ROOT/'results/27_separations.json')}
    if named:
        separate={key(row):row for row in panel}
        for row in payload('32_named_panel'):
            if row['state']=='provisional':
                if key(row) in separate:
                    separate[key(row)]['strata']=sorted(set(separate[key(row)]['strata']+row['strata']))
                else:
                    separate[key(row)]=row
        panel=list(separate.values())
        refs.update({row['ref']:row for row in payload('37_named_refs')})
        unique_routes={(key(row),row['target']):row for row in routes}
        for row in payload('36_named_routes'):
            unique_routes.setdefault((key(row),row['target']),row)
        routes=list(unique_routes.values())
        separations.update(tuple(sorted((r['a'],r['b']))) for r in read(ROOT/'results/38_named_separations.json'))
    history=load_history(named=named)
    check(all(len(rows)==refs[ref]['n'] for ref,rows in history.items()),'A selected profile history is incomplete')
    exact_by_ref={ref:{key(row):row for row in rows} for ref,rows in history.items()}
    incoming_by_key={key(row):row for row in panel}
    check(len(panel)==len(incoming_by_key)<=400,'Pilot panel is larger than approved or has repeated positions')
    edges=defaultdict(list)
    candidate_pairs=set()
    for edge in routes:
        edges[key(edge)].append(edge)

    @lru_cache(maxsize=None)
    def corroborated_typo(focal,target):
        incoming=incoming_by_key[focal]
        account=incoming['account']
        if not account:
            return None
        for row in sorted(history.get(target,()),key=key):
            if row['account']!=account or row['w']==incoming['w'] or row['paper']==incoming['paper']:
                continue
            _,operation=compare(incoming['block'],row['block'])
            if operation=='one_token_edit_requires_review' and (
                set(incoming['aff']) & set(row['aff']) or set(incoming['team']) & set(row['team'])
            ):
                return position(row)
        return None

    for focal,candidates in edges.items():
        strong=sorted({e['target'] for e in candidates if plausible(e) or (
            e['account_evidence'] and corroborated_typo(focal,e['target']))})
        if len(strong)<=12 and all(e['all_candidates']<=12 for e in candidates):
            candidate_pairs.update(combinations(strong,2))

    @lru_cache(maxsize=None)
    def signals(ref):
        return pair_signals(history[ref])

    def evaluate_pair(a,b):
        left,right=history.get(a,[]),history.get(b,[])
        reason=history_block((a,b),history,separations,2)
        result=dict(a=a,b=b,left_account=refs[a]['account'],right_account=refs[b]['account'],
           left_affiliation_papers=0,right_affiliation_papers=0,left_collaborator_papers=0,right_collaborator_papers=0,
           witness=None)
        if reason:
            result['decision']=reason
            return result
        if not compatible_histories(left,right):
            result['decision']='incompatible_or_unconfirmed_history_names'
            return result
        account=result['left_account']
        if account and account==result['right_account']:
            for l in left:
                for r in right:
                    if l['account']==r['account']==account and compare(l['block'],r['block'])[0]=='compatible':
                        result['decision']='common_effective_orcid'
                        result['witness']=[position(l),position(r)]
                        return result
        l_index,r_index=signals(a),signals(b)
        found={kind:[{},{}] for kind in ('aff','team')}
        for context in l_index.keys() & r_index.keys():
            kind=context[0]
            found[kind][0].update(l_index[context])
            found[kind][1].update(r_index[context])
        for kind,name in (('aff','affiliation'),('team','collaborator')):
            for side,papers in zip(('left','right'),found[kind]):
                result[f'{side}_{name}_papers']=len(papers)
        for kind,rule in (('team','recurring_distinctive_collaborators_and_related_topics'),
                          ('aff','recurring_affiliation_and_related_topics')):
            if min(map(len,found[kind]))>=2:
                result['decision']=rule
                result['witness']=[position(min(papers.values(),key=key)) for papers in found[kind]]
                return result
        result['decision']='insufficient_direct_profile_evidence'
        return result

    pairs=[evaluate_pair(a,b) for a,b in sorted(candidate_pairs)]
    groups,supported=complete_groups(pairs,history,separations)
    survivors={}
    merge_rows=[]
    group_members={}
    for group in groups:
        destination=choose_survivor(group,history)
        group_members[destination]=group
        proof=[supported[pair] for pair in combinations(group,2)]
        merge_rows.append(dict(survivor=destination,members=group,proof=proof,
             explanation='Direct evidence aligns every pair of established profiles; their combined history has no duplicate paper, account conflict or verified separation.'))
        survivors.update({ref:destination for ref in group})

    proposals=[]
    decisions=[]
    for focal,incoming in incoming_by_key.items():
        candidates=edges.get(focal,[])
        options={}
        attempts=[]
        for edge in candidates:
            witness_ref=edge['target']
            target=survivors.get(witness_ref,witness_ref)
            membership=group_members.get(target,(target,))
            proposed_rule=plausible(edge)
            typo=corroborated_typo(focal,witness_ref) if edge['account_evidence'] and not edge['account_papers'] else None
            if typo:
                proposed_rule='exact_byline_orcid'
            reason=None
            chosen=None
            if not proposed_rule:
                reason='incompatible_or_unconfirmed_exact_account_names' if edge['account_evidence'] else 'insufficient_context'
            elif any(ref not in history for ref in membership):
                reason='complete_history_bound'
            elif any(tuple(sorted((incoming['ref'],ref))) in separations for ref in membership):
                reason='verified_separation'
            else:
                target_rows=[r for ref in membership for r in history[ref]]
                target_accounts={r['account'] for r in target_rows if r['account']}
                if len(target_accounts)>1 or (incoming['account'] and target_accounts
                                               and incoming['account'] not in target_accounts):
                    reason='conflicting_effective_orcid'
                elif any(r['w']==incoming['w'] or r['paper']==incoming['paper'] for r in target_rows):
                    reason='same_paper_or_distinct_positions'
                elif proposed_rule!='exact_byline_orcid' and not compatible_histories([incoming],target_rows):
                    reason='incompatible_or_unconfirmed_target_history_names'
                else:
                    found=(edge['account_evidence'] if proposed_rule=='exact_byline_orcid' else edge['context_evidence'])
                    evidence=next((x for x in found if x.get('names','compatible')=='compatible'),None)
                    chosen=typo or (peer(evidence) if evidence else None)
                    check(chosen and key(chosen) in exact_by_ref[witness_ref],'A proposal lacks its exact witness')
            attempt=dict(target=target,witness_ref=witness_ref,rule=proposed_rule,blocker=reason,witness=chosen,
                         baseline_retrieved=edge['baseline_retrieved'],corroborated_name_typo=bool(typo))
            attempts.append(attempt)
            if reason:
                continue
            score=(100 if proposed_rule=='exact_byline_orcid' else
                   30+3*min(3,edge['coauthor_papers'] or 0)+2*min(3,edge['aff_papers'] or 0)
                   +int(bool(edge['related_subfield']))+int(bool(edge['dates_close'])))
            prior_option=options.get(target)
            if prior_option is None or score>prior_option['score']:
                options[target]={**attempt,'score':score,'proof_papers':edge['account_papers'] or edge['context_papers']}
        ranked=sorted(options.values(),key=lambda x:(-x['score'],x['target']))
        outcome='no_retrieved_candidate' if not candidates else 'all_candidates_blocked'
        best=None
        if candidates and candidates[0]['all_candidates']>12:
            outcome='candidate_cap'
        elif ranked:
            lead=ranked[0]
            lead_margin=100 if len(ranked)==1 else lead['score']-ranked[1]['score']
            if lead_margin>=3:
                best=lead
                outcome='proposed_attachment'
            else:
                outcome='competing_established_profiles'
        if candidates and all(x['blocker']=='same_paper_or_distinct_positions' for x in attempts):
            outcome='same_paper_or_distinct_positions'
        case=dict(incoming=incoming,outcome=outcome,attempts=attempts,choice=best,
                  candidate_count=candidates[0]['all_candidates'] if candidates else 0)
        decisions.append(case)
        if best:
            proposals.append(case)

    groups_of_incoming=defaultdict(list)
    for row in proposals:
        groups_of_incoming[row['choice']['target']].append(row)
    for target,cohort in groups_of_incoming.items():
        eligible=defaultdict(list)
        for case in cohort:
            eligible[case['incoming']['paper']].append(case)
        for conflicts in eligible.values():
            if len(conflicts)>1:
                high=max(x['choice']['score'] for x in conflicts)
                sole=sum(x['choice']['score']==high for x in conflicts)==1
                for c in conflicts:
                    if not (sole and c['choice']['score']==high):
                        c['outcome']='same_paper_collision_between_incoming_bylines'
        accepted=[c for c in cohort if c['outcome']=='proposed_attachment']
        separated_refs={ref for a,b in combinations(sorted({c['incoming']['ref'] for c in accepted}),2)
                        if (a,b) in separations for ref in (a,b)}
        for c in accepted:
            if c['incoming']['ref'] in separated_refs:
                c['outcome']='verified_separation_between_incoming_profiles'
        accepted=[c for c in accepted if c['outcome']=='proposed_attachment']
        accounts={c['incoming']['account'] for c in accepted if c['incoming']['account']}
        history_rows=[r for ref in group_members.get(target,(target,)) for r in history[ref]]
        if len(accounts | {r['account'] for r in history_rows if r['account']})>1:
            for c in accepted:
                c['outcome']='joint_effective_orcid_conflict'
        for c in accepted:
            if c['outcome']=='proposed_attachment':
                c['outcome']='profile_addition'
                exact=c['choice']['rule']=='exact_byline_orcid'
                explanation=('A compatible full name and the same effective ORCID occur on a separate paper of the established profile.'
                             if exact else 'A compatible byline name is supported by corroborating coauthor or affiliation evidence on the established profile.')
                if c['choice']['corroborated_name_typo']:
                    explanation='The same effective ORCID appears on a separate paper. Shared affiliation or coauthor evidence corroborates a one-letter variation in one name token.'
                if target in group_members:
                    explanation+=' Direct history checks consolidated competing established references before this placement.'
                c['explanation']=explanation
        final=history_rows+[c['incoming'] for c in accepted if c['outcome']=='profile_addition']
        check(len({x['paper'] for x in final})==len(final) and len({x['w'] for x in final})==len(final)
              and len({x['account'] for x in final if x['account']})<=1,'A batch conflict slipped through')

    by_source=defaultdict(list)
    for c in decisions:
        if c['outcome']=='profile_addition':
            by_source[c['incoming']['ref']].append(c)
    redirects=[]
    for source,changes in by_source.items():
        if len(changes)!=refs[source]['n']:
            continue
        targets={c['choice']['target'] for c in changes}
        if len(targets)==1:
            redirects.append(dict(source=source,target=next(iter(targets)),reason='all_source_bylines_placed'))
        else:
            retained=min(changes,key=lambda c:(c['choice']['score'],key(c['incoming'])))
            retained['outcome']='retained_reference_after_split'
            retained.pop('explanation',None)
    for group in merge_rows:
        redirects.extend(dict(source=ref,target=group['survivor'],reason='established_profile_merge')
                         for ref in group['members'] if ref!=group['survivor'])
    accepted=[c for c in decisions if c['outcome']=='profile_addition']
    check(len({r['source'] for r in redirects})==len(redirects)
          and not ({r['source'] for r in redirects}&{r['target'] for r in redirects}),
          'The proposed redirect edges are ambiguous or chained')
    sample_counts={}
    for stratum in sorted({s for row in panel for s in row['strata']}):
        subset=[c for c in decisions if stratum in c['incoming']['strata']]
        sample_counts[stratum]=dict(bylines=len(subset),with_candidate=sum(c['candidate_count']>0 for c in subset),
                                  additions=sum(c['outcome']=='profile_addition' for c in subset))
    outcome=dict(panel=len(panel),candidate_bylines=sum(c['candidate_count']>0 for c in decisions),
        additions=len(accepted),exact_orcid_additions=sum(c['choice']['rule']=='exact_byline_orcid' for c in accepted),
        new_candidate_additions=sum(not c['choice']['baseline_retrieved'] for c in accepted),
        already_retrieved_exact=sum(any(a['baseline_retrieved'] for a in c['attempts']) for c in decisions),
        no_orcid_additions=sum(c['incoming']['account'] is None for c in accepted),
        attached_after_profile_merge=sum(c['choice']['target'] in group_members for c in accepted),
        pairs_evaluated=len(pairs),pairs_with_direct_support=len(supported),established_groups_merged=len(groups),
        established_refs_retired=sum(len(g)-1 for g in groups),
        provisional_refs_retired=sum(r['reason']=='all_source_bylines_placed' for r in redirects),
        rejected_same_paper_edges=sum(a['blocker']=='same_paper_or_distinct_positions' for c in decisions for a in c['attempts']),
        stratum=sample_counts,outcomes=dict(Counter(c['outcome'] for c in decisions)),
        pair_outcomes=dict(Counter(p['decision'] for p in pairs)),published=False,ai_calls=0)
    output=ROOT/'with-named-checks' if named else ROOT
    output.mkdir(exist_ok=True)
    save(output/'pilot-summary.json',outcome)
    save(output/'pilot-decisions.json',decisions)
    save(output/'pilot-profile-merges.json',merge_rows)
    save(output/'pilot-profile-pairs.json',pairs)
    save(output/'pilot-redirects.json',sorted(redirects,key=lambda r:r['source']))
    print(json.dumps(outcome,indent=2))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--named',action='store_true')
    plan(named=parser.parse_args().named)
