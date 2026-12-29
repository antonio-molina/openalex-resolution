"""Audit the scaled draft and render both private evidence reports."""
from collections import Counter, defaultdict
from html import escape
import json

from .extract import check
from .likely_match_scale import ROOT
from .publish_2026 import read
from .publish_equilibrium import ROOT as PUBLISHED
from .scope_reconciliation import save
from .seed_affiliation_review_html import e, item_list, paper_line, write_report

STAGES=dict(census='47census', explanations='48explanations', redirects='50redirect_audit',
            manual='51manual_audit',routes='62route_audit',works='63work_audit',positions='64byline_keys',
            witnesses='65witness_membership')


def table(stage, root=ROOT):
    return read(root/'results'/f'{stage}.json')


def census():
    state={label:{k:int(v) for k,v in table(stage)[0].items()} for label,stage in STAGES.items()}
    snapshot=state['census']
    explanations=state['explanations']
    redirect=state['redirects']
    routes=state['routes']
    baseline=read(PUBLISHED/'release.json')['manifest']
    previous=baseline['established_profiles']+baseline['provisional_profiles']
    net=previous-snapshot['active_profiles']
    check(net==redirect['retired_profiles']-redirect['created_profiles'],
          'The net catalog change does not match the retained and redirected references')
    check(snapshot['active_profiles']==snapshot['established_profiles']+snapshot['provisional_profiles']
          and snapshot['bylines']==baseline['authorships']==state['positions']['positions']
          ==state['positions']['unique_positions'] and snapshot['merged_nodes']==routes['nodes'],
          'The draft lost or duplicated a profile or exact byline')
    check(explanations['original_holds']==explanations['holds_lifted']==baseline['existing_assigned_holds']
          and not (explanations['missing_moved_explanations']+explanations['missing_hold_explanations']),
          'Hold lift or final explanations differ from the approved policy')
    check(not (snapshot['repeated_work_profiles'] or snapshot['multiple_account_profiles'] or snapshot['mixed_status_profiles']),
          'Resulting profiles have a direct structural contradiction')
    check(redirect['historic_redirects_preserved']==baseline['profile_redirects']
          and not redirect['historic_source_overlap'] and not redirect['invalid']
          and redirect['retired_profiles']==redirect['unique_sources']==routes['retires_published_ref'],
          'The visible redirect registry would change or contain an invalid route')
    check(routes['nodes']==routes['unique_sources'] and not (routes['chained_or_cyclic'] or routes['invalid_witness']
          or routes['missing_explanation'] or state['manual']['merged_verified_distinct_pairs']),
          'A proposed route splits, chains, has no exact witness, or joins a verified separation')
    check(state['witnesses']['route_witnesses']==routes['nodes'] and not state['witnesses']['invalid'],
          'An accepted publication witness does not belong to its exact profile and work version')
    check(state['works']['unique_work_ids']==state['works']['scoped_works']==baseline['works']
          and not state['works']['missing_versions'],'Scope differs from the published importer snapshot')
    pinned=ROOT/'inputs-review-before.json'
    check(read(pinned if pinned.exists() else ROOT/'inputs-complete-before.json')==
          read(ROOT/'inputs-after.json'),'A baseline pin changed')
    cost=read(ROOT/'cost-summary.json')
    result=dict(baseline=baseline['release_id'],published=False,prior_profiles=previous,
               net_profiles_retired=net,**state,cost=cost)
    save(ROOT/'summary.json',result)
    return result


def paper(row):
    return paper_line(dict(work_id=f'https://openalex.org/W{row["w"]}',title=row['title'],
                           doi=row['doi'],publication_date=row['published']))


def position(row):
    return row['w'],row['k'],row['ts']


def example(case, evidence, profiles):
    source=case['source']
    target=case['target']
    work=evidence[(source,position(case['incoming']))]
    peer=evidence.get((case['support_ref'],position(case['supporting']))) if case['supporting'] else None
    outcome=case['outcome'].replace('_',' ').capitalize()
    recent={}
    for row in sorted(profiles[target],key=lambda p:(p['published'] or '',p['w']),reverse=True):
        recent.setdefault(row['doi'] or row['w'],row)
    history=list(recent.values())[:5]
    names=' / '.join(dict.fromkeys(r['raw_name'] for r in history if r['raw_name']))
    affs=sorted({a for r in history for a in r['affiliations']})
    label='Proposed profile' if case['panel']=='addition' else 'Candidate profile'
    panel=(f'<h2>{label}</h2><p>{e(names)} · {e(case["target_state"])} · {case["current_target_bylines"]:,} bylines</p>'
           f'<p><code>{e(target)}</code></p><h3>Affiliations on displayed works</h3>{item_list(affs)}'
           '<h3>Recent works</h3><ol>'+''.join(f'<li>{paper(r)}</li>' for r in history)+'</ol>') if target else (
           '<h2>Candidate profile</h2><p>No eligible candidate was retrieved.</p>')
    score=f'<p>Rank {case["score"]:,}</p>' if case['score'] is not None else ''
    second=f'<p>Next ranked candidate {case["runner_score"]:,}</p>' if case['runner_score'] is not None else ''
    reason=case['explanation'] or outcome
    original_hold='<p>This byline entered matching after the legacy hold gate was lifted.</p>' if case['incoming_previous_state']=='grouped_on_hold' else ''
    search=' '.join((work['title'] or '',work['raw_name'] or '',source,target or '',outcome,reason,*work['affiliations']))
    return (f'<details class="case" data-search="{escape(search.casefold(),quote=True)}"><summary><div>'
            f'<strong>{e(work["title"] or "Untitled work")}</strong><span>{e(work["raw_name"])}</span></div>'
            f'<div><strong>{e(outcome)}</strong></div></summary><div class="card-content">'
            f'<section><h2>Incoming authorship</h2>{paper(work)}<p>{e(work["raw_name"])} · author position {work["k"]+1}</p>'
            f'<p>Raw ORCID · {e(work["raw_orcid"] or "None")}<br>Version · {e(work["ts"])}</p>{original_hold}'
            f'<h3>Raw affiliation</h3>{item_list(work["affiliations"])}</section><section>{panel}</section>'
            f'<section class="evidence"><h2>Decision and evidence</h2><p>{e(reason)}</p>{score}{second}'
            f'{paper(peer) if peer else ""}</section></div></details>')


def render(result, *, root=ROOT):
    evidence={}
    profiles=defaultdict(list)
    for record in table('58review_details',root):
        row=json.loads(record['payload'])
        evidence[row['ref'],position(row)]=row
        profiles[row['ref']].append(row)
    cases=[json.loads(r['payload']) for r in table('59review_cases',root)]
    counts=Counter()
    for item in table('53decision_counts',root):
        counts[item['outcome']]+=int(item['nodes'])
    reports={}
    for panel,name,title in (
        ('addition','profile-additions.html','Proposed additions and profile consolidations'),
        ('retained','retained-or-rejected.html','Retained profiles, separate bylines and declined proposals'),
    ):
        strata=defaultdict(list)
        for case in cases:
            if case['panel']==panel:
                strata[case['outcome']].append(case)
        selected=[group[pos] for pos in range(max(map(len,strata.values()),default=0))
                  for group in strata.values() if pos<len(group)][:100]
        total=counts['profile_addition'] if panel=='addition' else sum(counts.values())-counts['profile_addition']
        desc=f'{total:,} profile-node outcomes. The report shows {len(selected):,} deterministic examples across decision reasons.'
        write_report(root/name,title,desc,[example(c,evidence,profiles) for c in selected])
        reports[name]=dict(total=total,examples=len(selected))
    save(root/'review-reports.json',dict(reports=reports,decision_counts=dict(counts),net_profiles_retired=result['net_profiles_retired'],
                                        bylines_moved=result['census']['bylines_moved'],cost=result['cost']))


if __name__=='__main__':
    render(census())
