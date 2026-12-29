"""Form fully supported provisional components before testing established targets."""
from collections import Counter, defaultdict
from html import escape
from itertools import combinations, product
import os

from .account_index import ROOT
from .compatible_names import compare, tokens
from .evidence import orcid, yes
from .extract import check
from .newest_profile_score import history
from .orcid_misalignment_evidence import clean_doi
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report

MAX_REFS = 128
MAX_WITNESSES = 1024
MAX_HISTORY = 128
RULE = 'compatible_indexed_orcid_complete_link_v1'


def blockers(profile, account):
    rows = profile['members']
    if profile['held'] or profile['state'] not in {'grouped','provisional'} or any(
        yes(row['explicit_hold']) for row in rows
    ):
        return 'active_or_reviewed_identity_hold'
    if profile['size'] != len(rows) or profile['size'] > MAX_HISTORY:
        return 'incomplete_profile_history'
    if any(yes(r['repeated']) for r in rows):
        return 'repeated_account_or_name_on_work'
    if {r['account'] for r in rows if r['account']} != {account}:
        return 'conflicting_effective_orcids'
    if len({r['w'] for r in rows}) != len(rows):
        return 'profile_repeated_on_work'
    names = {r['raw_name'] for r in rows if r['raw_name']}
    if any(compare(a,b)[0]=='conflict' for a,b in combinations(sorted(names),2)):
        return 'incompatible_names_inside_profile'
    return None


def assess(a, b, account):
    left,right = a['members'], b['members']
    for key in ('w','doi'):
        keys=[{clean_doi(r[key]) if key=='doi' else r[key] for r in rows}-{None} for rows in (left,right)]
        if keys[0] & keys[1]:
            return dict(reason='shared_work_or_doi')
    for x,y in product({r['raw_name'] for r in left},{r['raw_name'] for r in right}):
        if compare(x,y)[0]=='conflict':
            return dict(reason='incompatible_full_names')
    options=[]
    for x,y in product((r for r in left if r['account']==account),(r for r in right if r['account']==account)):
        a_title, b_title=tokens(x['title']),tokens(y['title'])
        if len(a_title)>=5 and a_title==b_title:
            continue
        compatible, operation=compare(x['raw_name'],y['raw_name'])
        if compatible=='compatible':
            priority=(bool(clean_doi(x['doi']) and clean_doi(y['doi'])),x['published'] or '',y['published'] or '')
            options.append((priority,x,y,operation))
    if not options:
        return dict(reason='missing_direct_compatible_account_witness')
    _,x,y,operation=max(options,key=lambda e:e[0])
    return dict(reason='supported',left=x,right=y,name_operation=operation)


def focal_component(start, neighbors):
    seen={start}
    pending=[start]
    while pending:
        for ref in neighbors[pending.pop()]-seen:
            seen.add(ref)
            pending.append(ref)
    return seen


def details(case, profiles):
    source=case['profile_ref']
    focal=next(r for r in profiles[source]['members'] if (r['w'],r['k'],r['ts'])==(case['w'],case['k'],case['ts']))
    account=orcid(case['account'])
    result=dict(case, source=source, focal=focal, decision='retain', reason=None, component=[source],
                candidate_count=int(case['refs']), comparisons=[], stages=[], routes=[])
    if int(case['refs'])>MAX_REFS or int(case['positions'])>MAX_WITNESSES:
        return dict(result,reason='account_index_bound')
    check(len(profiles)==int(case['refs']),'Account index lost a live reference')
    entries=[(ref,p,p['account_entry']) for ref,p in profiles.items()]
    for ref,profile,entry in entries:
        actual=sum(r['account']==account for r in profile['members'])
        exact=profile['size']==len(profile['members'])
        check(actual<=int(entry['positions']) and (not exact or actual==int(entry['positions'])),
              'Account posting count differs from exact byline history')
    if blocked:=blockers(profiles[source],account):
        return dict(result,reason=blocked)
    # A conflict in the account's raw names can indicate an upstream assignment
    # error, including on an already held profile. Never use such an account here.
    account_rows=[r for p in profiles.values() for r in p['members'] if r['account']==account]
    names=sorted({r['raw_name'] for r in account_rows if r['raw_name']})
    conflict=next(((a,b) for a,b in combinations(names,2) if compare(a,b)[0]=='conflict'),None)
    if conflict:
        return dict(result,reason='account_has_clear_name_conflict',conflicting_names=list(conflict))
    if any(blockers(p,account) in {'conflicting_effective_orcids','incompatible_names_inside_profile'}
           for p in profiles.values()):
        return dict(result,reason='account_touches_conflicting_profile')
    if sum(int(p['account_entry']['positions']) for p in profiles.values())!=len(account_rows):
        return dict(result,reason='account_postings_incomplete')

    screened={ref:blockers(p,account) for ref,p in profiles.items()}
    for ref, reason in sorted(screened.items()):
        if reason:
            result['comparisons'].append(dict(ref=ref,reason=reason))
    if any(screened[ref]=='active_or_reviewed_identity_hold' or int(profiles[ref]['account_entry']['guarded'])
           for ref in profiles):
        return dict(result,reason='account_has_held_or_repeated_posting')
    if any(n>1 for n in Counter(r['w'] for r in account_rows).values()):
        return dict(result,reason='account_repeated_on_work')

    provisional=sorted(ref for ref in profiles if not screened[ref] and profiles[ref]['state']=='provisional')
    established=sorted(ref for ref in profiles if not screened[ref] and profiles[ref]['state']=='grouped')
    neighbors={ref:set() for ref in provisional}
    cache={}
    def comparison(a,b):
        if (a,b) not in cache:
            cache[a,b]=assess(profiles[a],profiles[b],account)
        return cache[a,b]

    for a,b in combinations(provisional,2):
        evidence=comparison(a,b)
        if evidence['reason']=='supported':
            neighbors[a].add(b)
            neighbors[b].add(a)
    for ref in provisional:
        if ref!=source:
            result['comparisons'].append(dict(ref=ref,**comparison(source,ref)))
    component=sorted(focal_component(source,neighbors))
    if any(b not in neighbors[a] for a,b in combinations(component,2)):
        return dict(result,reason='provisional_component_has_an_unsupported_bridge',component=component)
    result['component']=component
    result['stages'].append(dict(stage='provisional',refs=component))
    preferred=sorted(component,key=lambda ref:(-profiles[ref]['size'],ref))[0]

    winners=[]
    partial=[]
    for ref in established:
        evidence=[comparison(member,ref) for member in component]
        supported=sum(e['reason']=='supported' for e in evidence)
        verdict='supported' if supported==len(component) else (
            'partial_component_support' if supported else 'no_compatible_complete_component')
        result['comparisons'].append(dict(ref=ref,reason=verdict,
               members_checked=len(evidence),members_supported=supported,
               component_checks=dict(zip(component,evidence))))
        if supported==len(component):
            winners.append(ref)
        elif supported:
            partial.append(ref)
    result['stages'].append(dict(stage='established',full_targets=winners,partial_targets=partial))
    if len(winners)==1 and not partial:
        target=winners[0]
        decision, reason='attach','single_established_target_supports_whole_component'
    elif len(component)>1:
        target=preferred
        decision, reason='provisional_merge','complete_pairwise_provisional_support'
    else:
        why='competing_established_targets' if len(winners)>1 or partial else 'no_compatible_established_target'
        return dict(result,reason=why)
    result.update(decision=decision,reason=reason,target=target)
    result['routes']=[dict(source=ref,target=target,provenance=comparison(ref,target),size=profiles[ref]['size'])
                      for ref in component if ref!=target]
    check(all(r['provenance']['reason']=='supported' for r in result['routes']),'Missing final direct proof')
    for route in result['routes']:
        route['positions']=[dict(w=r['w'],k=r['k'],ts=r['ts'],profile_ref=target,reason=reason,rule=RULE)
                            for r in profiles[route['source']]['members']]
    return result


def read_profiles():
    profiles={}
    for p in read(ROOT/'results/16profiles.json'):
        p['size']=int(p['size'])
        p['held']=yes(p['held'])
        for r in p['members']:
            r['account']=orcid(r['account'])
            r['affiliations']=r.get('affiliations') or []
        profiles[p['ref']]=p
    return profiles


def render(results,profiles,truth):
    for positive,filename,title in (
        (True,'profile-additions.html','Proposed profile additions'),
        (False,'retained-or-rejected.html','Retained profiles and declined proposals'),
    ):
        cards=[]
        shown=Counter()
        for d in results:
            if (bool(d['routes'])!=positive) or (not positive and shown[d['stratum']]>=30):
                continue
            shown[d['stratum']]+=1
            r=d['focal']
            name=escape(r['raw_name'] or '')
            title_text=escape(r['title'] or 'Untitled')
            note=escape(d['reason'].replace('_',' '))
            affiliation=escape(' | '.join(r['affiliations']) or 'No raw affiliation')
            activity=''
            if d.get('target'):
                activity=history(profiles,d['target'])
                for route in d['routes']:
                    p=route['provenance']
                    verdict=truth.get(route['source'],{}).get('verdict','outside validation sample')
                    def witness(side):
                        x=p[side]
                        return (f"{escape(x['title'] or 'Untitled')} · {escape(x['raw_name'] or '')} · "
                                f"W{escape(x['w'])}, author position {int(x['k'])+1}, {escape(x['ts'])}")
                    activity+=f"<p>{escape(route['source'])} · {route['size']} bylines · {escape(verdict.replace('_',' '))}</p>"
                    activity+=f"<p>{witness('left')}<br>{witness('right')}</p>"
            nested=''.join(f"<li><details><summary>{escape(c['ref'])} · {escape(c['reason'].replace('_',' '))}"
                           f"</summary>{history(profiles,c['ref'])}</details></li>" for c in d['comparisons'][:5])
            if d.get('conflicting_names'):
                activity+=f"<p>Conflicting names: {escape(' / '.join(d['conflicting_names']))}</p>"
            search=' '.join((r['title'] or '',r['raw_name'] or '',d['source'],d.get('target',''),d['reason'],*r['affiliations']))
            cards.append(f"""<details class="case" data-search="{escape(search.casefold(),quote=True)}">
<summary><div><strong>{title_text}</strong><span>{name} · {escape(r['published'] or r['y'])}</span></div>
<div class="summary-profile"><span>{escape(d['stratum'].replace('_',' '))}</span><strong>{escape(d['decision'].replace('_',' '))}</strong></div></summary>
<div class="card-content"><section><h2>Incoming work</h2><p>{affiliation}</p>
<p><a href="https://openalex.org/W{escape(r['w'])}">W{escape(r['w'])}</a> · author position {int(r['k'])+1} · {escape(r['ts'])}</p>
<p>{escape(d['source'])}</p></section><section><h2>Final decision</h2><p>{note}</p>{activity}
<details><summary>Comparisons ({d['candidate_count']} indexed profiles, up to 5 shown)</summary>
<ul>{nested}</ul></details></section></div></details>""")
        write_report(ROOT/filename,title,'Newest-first ORCID account-index pilot. All decisions are unpublished.',cards[:100])


def main():
    profiles=read_profiles()
    by_account=defaultdict(dict)
    for ref, profile in profiles.items():
        for entry in profile['index_entries']:
            by_account[orcid(entry['account'])][ref]=dict(profile,account_entry=entry)
    panel=read(ROOT/'results/13panel.json')
    check(len(panel)==len({r['account'] for r in panel}), 'Duplicate ORCID block in pilot panel')
    results=[details(c,by_account[orcid(c['account'])]) for c in panel]
    routes=[route for d in results for route in d['routes']]
    counts=Counter(r['source'] for r in routes)
    overlapping={ref for ref,num in counts.items() if num>1}|(set(counts)&{r['target'] for r in routes})
    for d in results:
        if any({r['source'],r['target']} & overlapping for r in d['routes']):
            d.update(decision='retain',reason='overlapping_pilot_operations',routes=[])
            d.pop('target',None)
    final_routes=[r for d in results for r in d['routes']]
    moved=[(p['w'],p['k'],p['ts']) for r in final_routes for p in r['positions']]
    check(len(moved)==len(set(moved)),'More than one final explanation for a byline')
    check(all(not profiles[r['source']]['held'] and not profiles[r['target']]['held'] for r in final_routes),
          'A held profile would move')
    save(ROOT/'decisions.json',results)
    save(ROOT/'draft-routes.json',final_routes)
    audit=ROOT/'adjudication.json'
    render(results,profiles,read(audit) if audit.exists() else {})


if __name__=='__main__':
    os.umask(0o077)
    main()
