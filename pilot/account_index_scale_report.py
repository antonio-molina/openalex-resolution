"""Reconcile the corpus run and render private standard review reports."""
from collections import defaultdict
import csv
from html import escape
import os

from .account_index_scale import ROOT
from .compatible_names import compare
from .extract import check
from .orcid_review import orcid_path
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report


def result(stage):
    return read(ROOT/'results'/f'{stage}.json')


def singleton(stage):
    return {key:int(value) for key,value in result(stage)[0].items()}


def card(case, all_members):
    refs=(case['source'],case['target'])
    source, target=(all_members.get(ref,[]) for ref in refs)
    check(source and (not refs[1] or target),'Missing review profile evidence')
    positive=case.get('decline') is None
    account=orcid_path(case['account'])
    if positive:
        incoming=next(r for r in source if (r['w'],r['k'],r['ts'])==(case['lw'],case['lk'],case['lts']))
        supporting=next(r for r in target if (r['w'],r['k'],r['ts'])==(case['rw'],case['rk'],case['rts']))
        check(compare(incoming['raw_name'],supporting['raw_name'])[0]=='compatible','Review witness name failed replay')
        decision='Attach to established profile' if case['target_state']=='grouped' else 'Consolidate under provisional profile'
        explanation=('The same effective ORCID and compatible names supported every provisional pair and the single established target.'
                     if case['target_state']=='grouped' else
                     'Every pair in the provisional component had a compatible name and the same effective ORCID.')
    else:
        incoming=source[0]
        supporting=None
        decision='Retain published reference'
        explanation=case['decline'].replace('_',' ')
    def paper(r):
        return (f'<p><a href="https://openalex.org/W{escape(r["w"])}">{escape(r["title"] or "Untitled")}</a>'
                f' · {escape(r["raw_name"] or "")} · {escape(r["published"] or r["y"])}</p>'
                f'<p>Author position {int(r["k"])+1} · {escape(r["ts"])}</p>'
                f'<p>{escape(" | ".join(r["affiliations"] or []) or "No raw affiliation recorded")}</p>')
    search=' '.join((incoming['title'] or '',incoming['raw_name'] or '',account,refs[0],refs[1] or '',
                     explanation,*(incoming['affiliations'] or [])))
    panel=''
    if target:
        recents=''.join(f'<li>{paper(r)}</li>' for r in target[:5])
        aliases=' / '.join(sorted({r['raw_name'] for r in target if r['raw_name']}))
        panel=(f'<h2>Candidate profile</h2><p>{escape(aliases)}</p><p><code>{escape(refs[1])}</code> · '
               f'{escape(target[0]["state"])}'
               f'{(" · "+str(int(case["target_bylines"]))+" current bylines · "+str(int(case["bylines"]))+" incoming bylines") if positive else ""}</p>'
               f'<h3>Recent works and observed affiliations</h3><ol>{recents}</ol>')
    cohort=f'<p>{escape(case["cohort"].replace("_"," "))}</p>' if case.get('cohort') else ''
    proof=f'<h3>Supporting work on the candidate</h3>{paper(supporting)}' if supporting else ''
    pattern=f'<p>Name operation · {escape(case["name_operation"].replace("_"," "))}</p>' if positive else ''
    return f"""<details class="case" data-search="{escape(search.casefold(),quote=True)}">
<summary><div><strong>{escape(incoming['title'] or 'Untitled')}</strong><span>{escape(incoming['raw_name'] or '')} · {escape(incoming['published'] or incoming['y'])}</span></div>
<div class="summary-profile"><strong>{escape(decision)}</strong></div></summary>
<div class="card-content"><section><h2>Incoming work</h2>{paper(incoming)}
<p>Source profile <code>{escape(refs[0])}</code></p><p>Effective ORCID <a href="https://orcid.org/{account}">{account}</a></p>
</section><section><h2>Final decision</h2>{cohort}<p>{escape(explanation)}</p>{pattern}{proof}</section>
<section class="recent">{panel}</section></div></details>"""


def render(positive_description=None):
    titles={(r['w'],r['ts']):r for r in result('36review_titles')}
    members=defaultdict(list)
    for r in result('35review_details'):
        check((r['w'],r['ts']) in titles,'Missing exact work title/author alignment')
        r.update(titles[r['w'],r['ts']])
        members[r['ref']].append(r)
    for rows in members.values():
        rows.sort(key=lambda r:r['published'] or '',reverse=True)
    cases=result('37review_cases')
    plus=[card(c,members) for c in cases if c.get('decline') is None]
    minus=[card(c,members) for c in cases if c.get('decline') is not None]
    check(len(plus)<=100 and len(minus)<=100,'Excess examples')
    write_report(ROOT/'profile-additions.html','Proposed profile additions',
                 positive_description or 'Exact ORCID index and provisional-first clustering over the complete 2014–2026 corpus.',plus)
    write_report(ROOT/'retained-or-rejected.html','Retained profiles and declined cases',
                 'Examples selected across recorded abstention reasons. Published references are retained.',minus)
    return dict(additions=dict(file='profile-additions.html',examples=len(plus)),
                retained=dict(file='retained-or-rejected.html',examples=len(minus)))


def main():
    before=singleton('12corpus_audit')
    route=singleton('29route_audit')
    membership=singleton('30membership_audit')
    overlay=singleton('31overlay_audit')
    coverage=singleton('32account_coverage')
    redirects=singleton('38redirect_audit')
    check(coverage['expected']==coverage['scored_rows']==coverage['scored_accounts'] and
          not (coverage['unexpected'] or coverage['internal_errors']),'Account scoring audit failed')
    check(not any(route[k] for k in ('invalid_route','invalid_state','protected_moves','invalid_proof')) and
          route['routes']==route['distinct_sources'],'Draft route audit failed')
    check(membership['participating_bylines']==membership['expected_positions'] and not any(
          membership[k] for k in ('work_conflicts','doi_conflicts','account_conflicts')),'Membership audit failed')
    check(overlay['positions']==before['positions'] and overlay['held']==before['held']
          and overlay['moved']==route['moved']
          and overlay['grouped']==before['grouped']+route['established_moves']
          and overlay['provisional']==before['provisional']-route['established_moves']
          and not any(overlay[k] for k in ('protected_moves','correction_error','missing_reference')),
          'Draft overlay audit failed')
    check(not (redirects['retiring_refs_already_historical'] or redirects['potential_cycle']),
          'Existing redirect references would become ambiguous')
    check(read(ROOT/'inputs-before.json')==read(ROOT/'inputs-after.json'),'Published input fingerprint drift')
    years=result('39year_coverage')
    check([int(y['publication_year']) for y in years]==list(range(2026,2013,-1))
          and sum(int(y['bylines']) for y in years)==overlay['positions']
          and sum(int(y['proposed_route_bylines']) for y in years)==route['moved'],
          'The corpus-wide by-year coverage does not reconcile')
    with (ROOT/'cost-ledger.csv').open() as stream:
        costs=list(csv.DictReader(stream))
    check(costs[-1]['status']=='done','Outstanding BigQuery job')
    billed=sum(int(r['billed']) for r in costs if r['status']=='done')
    scan=float(costs[-1]['cumulative_usd'])
    storage=read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    budget=read(ROOT/'budget.json')
    receipt=dict(billed_bytes=billed,bigquery_read_estimated_usd=scan,
                 temporary_storage_estimated_usd=storage,ai_usd=0,publication_usd=0,
                 estimated_run_usd=scan+storage,prior_usd=budget['prior_usd'],budget_usd=budget['limit_usd'],
                 estimated_cumulative_usd=scan+storage+budget['prior_usd'],
                 remaining_usd=budget['limit_usd']-budget['prior_usd']-scan-storage)
    archive=read(ROOT/'archive-receipt.json')
    check(archive['rows']==route['routes'] and archive['moved_bylines']==route['moved'],'Archive mismatch')
    reports=render()
    save(ROOT/'review-reports.json',dict(reports=reports,route_totals=route,costs=receipt))
    save(ROOT/'summary.json',dict(before=before,index=result('15frame_audit'),gates=result('19gate_audit'),
                                 decision_reasons=result('28decisions_audit'),coverage=coverage,routes=route,
                                 membership=membership,after_draft=overlay,redirects=redirects,by_year=years,costs=receipt,archive=archive,
                                 unchanged_inputs=True,published=False))
    print(route, overlay, receipt)


if __name__=='__main__':
    os.umask(0o077)
    main()
