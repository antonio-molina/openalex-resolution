"""Score a fixed sample and build a reversible, exact-position draft."""
from collections import Counter, defaultdict
from itertools import product
import json

from .compatible_names import compare
from .evidence import norm, orcid
from .extract import check
from .likely_match_extract import ROOT
from .publish_2026 import read
from .scope_reconciliation import save

RULE='likely_match_v1'


def records(name):
    return [json.loads(row['payload']) for row in read(ROOT/'results'/f'{name}.json')]


def key(row):
    return int(row['w']), int(row['k']), row['ts']


def same_seed(a,b):
    return bool(a['seed'] and int(a['seed'])>0 and a['seed']==b['seed'])


def affiliations(row):
    return {norm(a) for a in row['affiliations'] if len(norm(a))>=24}


def match(a,b,rarity,masked):
    name,op=compare(a['raw_name'],b['raw_name'])
    if name=='conflict':
        return None
    seed=same_seed(a,b)
    account=bool(not masked and orcid(a['account']) and orcid(a['account'])==orcid(b['account']))
    exact_aff=affiliations(a)&affiliations(b)
    context_aff=set(a['institutions'])&set(b['institutions'])
    coauthors=(set(a['coauthors'])&set(b['coauthors']))-{a['block'],b['block']}
    topic=bool(a['topic'] and a['topic']==b['topic'])
    subfield=bool(a['subfield'] and a['subfield']==b['subfield'])
    timed=bool(a['year'] and b['year'] and abs(a['year']-b['year'])<=5)
    aff=bool(exact_aff or context_aff)
    typo=op=='one_token_edit_requires_review'
    if name!='compatible' and not (typo and (account or (seed and (aff or coauthors)) or (aff and coauthors))):
        return None
    if account:
        path='effective_orcid'
    elif seed and (rarity<=40 or aff or coauthors or (timed and subfield and rarity<=120)):
        path='same_openalex_id'
    elif coauthors or (exact_aff and (rarity<=20 or (subfield and timed))) or (context_aff and subfield and timed and rarity<=40):
        path='cross_openalex_id'
    else:
        return None
    points=dict(account=12*account,seed=4*seed,name=2 if name=='compatible' else 1,
                affiliation=3 if exact_aff else 2 if context_aff else 0,
                coauthors=min(5,3+(len(coauthors)-1)) if coauthors else 0,
                topic=2 if topic else int(subfield),dates=int(timed),uncommon_name=int(0<rarity<=12))
    return dict(path=path,operation=op,points=points,score=sum(points.values()),
        shared_affiliations=sorted(exact_aff),shared_coauthors=sorted(coauthors),witness=b)


def veto(a,b,apart,masked=False):
    if frozenset((a['ref'],b['ref'])) in apart:
        return 'prior_verified_separation'
    if not masked and len({orcid(x) for x in a['accounts']+b['accounts']}-{None})>1:
        return 'conflicting_effective_orcids'
    if any(compare(n,m)[0]=='conflict' for n,m in product(a['names'],b['names'])):
        return 'incompatible_full_names'
    return None


def focal_profile(profile,row):
    return dict(profile,names=[row['raw_name']],accounts=[row['account']] if row['account'] else [])


def evaluate(case, focal, profiles, history, guards, apart):
    selected=profiles[case['ref']]
    masked=case['stratum']=='masked_control'
    held=case['stratum']=='former_hold'
    source=focal_profile(selected,focal) if held or masked else selected
    options=[]
    nominees=list(case['candidates'] or [])
    if held and not any(n['ref']==case['ref'] for n in nominees):
        nominees.append(dict(ref=case['ref']))
    for nominee in nominees:
        ref=nominee['ref']
        if ref==case['ref'] and not (held or masked):
            continue
        target=profiles[ref]
        guard=guards.get((case['id'],ref),{})
        available=[b for b in history[ref] if key(b)!=key(focal)]
        comparison=dict(ref=ref,profile_size=target['size'],profile_state=target['state'])
        candidate_names={b['raw_name'] for b in available if b['raw_name']}
        if ref==case['ref'] and (held or masked):
            remaining=[n for n in target['names'] if n!=focal['block'] or n in {b['block'] for b in available}]
            target=dict(target,names=sorted(candidate_names|set(remaining)),
                        accounts=[r['account'] for r in available if r['account']])
        conflict='separate_author_positions_on_same_work' if guard.get('distinct_positions') else veto(source,target,apart,masked)
        compatible=[m for b in available if b['paper']!=focal['paper']
                    if (m:=match(focal,b,int(case['name_refs']),masked))]
        if conflict or not compatible:
            options.append(dict(comparison,reason=conflict or 'no_sensible_match'))
            continue
        best=max(compatible,key=lambda m:(m['score'],m['witness']['published'] or '',key(m['witness'])))
        independent=len({m['witness']['paper'] for m in compatible})
        options.append(dict(comparison,reason='sensible_candidate',evidence=best,
            rank=best['score']+min(2,independent-1),independent_papers=independent))
    valid=sorted((r for r in options if r['reason']=='sensible_candidate'),key=lambda r:(-r['rank'],r['ref']))
    return source,options,valid


def explain(option,margin):
    best=option['evidence']
    causes={'account':'the same effective ORCID','seed':'the same OpenAlex author ID',
        'affiliation':'overlapping affiliations','coauthors':'shared distinctive collaborators',
        'topic':'related research topics','dates':'publications close in time'}
    signals=[label for field,label in causes.items() if best['points'][field]]
    sentence='The names are compatible, with '+', '.join(signals)+'.' if best['operation']!='one_token_edit_requires_review' else (
        'The names differ by one character in one name part, with '+', '.join(signals)+'.')
    if margin is not None:
        sentence+=' This profile has stronger matching evidence than the next candidate.'
    return sentence


def compatible_cluster(rows, incoming, profiles, apart):
    target=profiles[incoming['ref']]
    source=rows[0]['ref']
    if frozenset((source,target['ref'])) in apart:
        return False
    if len({orcid(x) for x in target['accounts']+[r['account'] for r in rows]}-{None})>1:
        return False
    if any(compare(r['raw_name'],n)[0]=='conflict' for r,n in product(rows,target['names'])):
        return False
    return True


def run():
    profiles={r['ref']:r for r in records('20profiles')}
    for profile in profiles.values():
        for field in ('accounts','names'):
            profile[field]=profile[field] or []
    details=records('19details')
    by_position={key(r):r for r in details}
    check(len(details)==len(by_position),'Duplicate source byline in raw detail')
    history=defaultdict(list)
    for row in details:
        history[row['ref']].append(row)
    guards={(r['id'],r['candidate']):r for r in records('22guards')}
    published={r['id']:r for r in records('23published')}
    cases=records('21cases')
    apart={frozenset(pair) for r in read(ROOT.parent/'established-subsets-01/review-constraints.json')
           for pair in r['separate_pairs']}
    check(len(cases)==len({r['id'] for r in cases})==len(published),'Sample misses pinned published positions')
    decisions=[]
    for case in cases:
        row=by_position[key(case)]
        check(row['ref']==published[case['id']]['profile_ref'] and row['state']==published[case['id']]['profile_state'],
              'Archived feature position differs from its published assignment')
        _,options,valid=evaluate(case,row,profiles,history,guards,apart)
        masked=case['stratum']=='masked_control'
        held=case['stratum']=='former_hold'
        own=next((x for x in options if x['ref']==row['ref']),None)
        decision=dict(id=case['id'],stratum=case['stratum'],focal=row,prior=published[case['id']],
            shortlist_count=len(options),candidate_count=case['candidate_count'],options=options,
            hold_unblocked=held)
        chosen=valid[0] if valid else None
        ambiguous=bool(len(valid)>1 and valid[0]['rank']==valid[1]['rank'])
        extras=[]
        if chosen and not masked:
            base=chosen['evidence']['witness']
            # Rival fragments may join the same root only with direct evidence of their own.
            # Complete small fragments are needed for a reliable work-by-work safety check.
            for rival in valid[1:]:
                members=history[rival['ref']]
                winner_members=history[chosen['ref']]
                if rival['ref'] in (row['ref'],chosen['ref']) or chosen['ref']==row['ref']:
                    continue
                if any(len(part)!=profiles[part[0]['ref']]['size'] for part in (members,winner_members)):
                    continue
                witness=rival['evidence']['witness']
                relation=match(witness,base,int(case['name_refs']),False)
                if (relation and (relation['path']=='effective_orcid' or
                     (relation['points']['seed'] and (relation['points']['affiliation'] or relation['points']['coauthors'])))
                     and not veto(profiles[rival['ref']],profiles[chosen['ref']],apart)
                     and not {b['w'] for b in members}&{b['w'] for b in winner_members}):
                    extras.append(dict(ref=rival['ref'],witness=witness,evidence=relation))
        bad_current=held and own and own['reason'] in ('incompatible_full_names','conflicting_effective_orcids',
                                    'prior_verified_separation','separate_author_positions_on_same_work')
        if ambiguous and valid[1]['ref'] not in {x['ref'] for x in extras}:
            decision.update(outcome='split_to_provisional' if bad_current else 'retained',
                            reason='evidence_cannot_distinguish_candidates',
                            explanation='Two candidates share the strongest evidence and the comparison cannot distinguish them.')
        elif chosen:
            margin=chosen['rank']-valid[1]['rank'] if len(valid)>1 and not ambiguous else None
            reason=chosen['evidence']['path']
            outcome='hold_cleared_in_place' if chosen['ref']==row['ref'] and held else 'proposed'
            decision.update(outcome=outcome,winner=chosen,reason=reason,extras=extras,
                            explanation=explain(chosen,margin),margin=margin)
        elif bad_current:
            decision.update(outcome='split_to_provisional',reason=own['reason'],
                explanation='The current assignment conflicts with the authorship evidence and no plausible alternative was found.')
        else:
            decision.update(outcome='retained',reason='no_sensible_candidate',
                            explanation='The available candidates have too little compatible evidence or show a direct contradiction.')
        decisions.append(decision)

    overlay=[]
    retired={}
    used=set()
    accumulated=defaultdict(list)
    created=0
    by_state=Counter()
    for d in sorted(decisions,key=lambda r:(-r.get('winner',{}).get('rank',0),r['id'])):
        if d['stratum']=='masked_control':
            continue
        row=d['focal']
        ref=row['ref']
        if ref in retired or key(row) in used:
            d['outcome']='covered_by_other_draft_move'
            continue
        if d['outcome']=='split_to_provisional' and profiles[ref]['size']>1:
            target=f'likely-pilot-provisional:{row["w"]}:{row["k"]}:{row["ts"]}'
            overlay.append(dict(position=key(row),old_ref=ref,new_ref=target,state='provisional',
                                case=d['id'],explanation=d['explanation']))
            used.add(key(row))
            created+=1
        elif d['outcome']=='hold_cleared_in_place':
            overlay.append(dict(position=key(row),old_ref=ref,new_ref=ref,state='grouped',
                                case=d['id'],explanation=d['explanation']))
            used.add(key(row))
        elif d['outcome']=='proposed':
            target=d['winner']['ref']
            if target in retired:
                d['outcome']='retained'
                d['reason']='target_already_retired_in_pilot'
                continue
            proposed=[(ref,[row] if d['hold_unblocked'] else history[ref],d['explanation'])]
            if not d['hold_unblocked'] and len(history[ref])!=profiles[ref]['size']:
                proposed=[(ref,[row],d['explanation'])]
            for rival in d['extras']:
                proposed.append((rival['ref'],history[rival['ref']],explain(rival,None)))
            for source,rows,explanation in proposed:
                conflict=(source in retired or bool(accumulated[source]) or
                    any(key(r) in used for r in rows) or not compatible_cluster(rows,d['winner'],profiles,apart)
                    or bool({r['w'] for r in rows}&{r['w'] for r in accumulated[target]})
                    or any(compare(a['raw_name'],b['raw_name'])[0]=='conflict'
                           or (a['account'] and b['account'] and a['account']!=b['account'])
                           for a,b in product(rows,accumulated[target])))
                if conflict:
                    if source==ref:
                        d['outcome']='retained'
                        d['reason']='conflict_in_combined_draft'
                        d['explanation']='The proposed changes could not be combined without an overlapping or incompatible assignment.'
                        break
                    continue
                target_state='provisional' if profiles[target]['state']=='provisional' else 'grouped'
                for member in rows:
                    overlay.append(dict(position=key(member),old_ref=source,new_ref=target,
                        state=target_state,case=d['id'],explanation=explanation))
                    used.add(key(member))
                    by_state[target_state]+=1
                accumulated[target].extend(rows)
                if len(rows)==profiles[source]['size']:
                    retired[source]=target
    check(len(overlay)==len(used) and not (set(retired)&set(retired.values())),'Draft routes are not disjoint')
    for d in decisions:
        if d['stratum']!='masked_control' and d['hold_unblocked'] and key(d['focal']) not in used:
            row=d['focal']
            state='provisional' if d['outcome']=='split_to_provisional' else 'grouped'
            if d['outcome']=='retained':
                d['explanation']='The legacy hold was lifted for matching. '+d['explanation']+' The prior reference was retained.'
            overlay.append(dict(position=key(row),old_ref=row['ref'],new_ref=row['ref'],
                state=state,case=d['id'],explanation=d['explanation']))
    check(len({tuple(d['position']) for d in overlay})==len(overlay),'Draft has duplicate positions')
    save(ROOT/'decisions.json',decisions)
    save(ROOT/'assignment-overlay.json',overlay)
    save(ROOT/'profile-redirects.json',retired)
    metrics=dict(rule=RULE,corpus_cases=sum(r['stratum']!='masked_control' for r in decisions),
        controls=sum(r['stratum']=='masked_control' for r in decisions),
        hold_bylines_reconsidered=sum(r['hold_unblocked'] for r in decisions),
        byline_moves=sum(row['old_ref']!=row['new_ref'] for row in overlay),retired_profiles=len(retired),
        created_profiles=created,net_profiles_retired=len(retired)-created,assignment_changes=len(overlay),
        moved_by_target_state=dict(by_state),
        outcomes={s:dict(Counter(r['outcome'] for r in decisions if r['stratum']==s))
                  for s in sorted({r['stratum'] for r in decisions})})
    save(ROOT/'pilot-metrics.json',metrics)
    print(metrics)


if __name__=='__main__':
    run()
