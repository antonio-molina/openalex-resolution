"""Reconcile indexed clustering outcomes, reviewed links and pilot costs."""
from collections import Counter
import csv
import os

from .account_index import PREVIOUS, ROOT
from .extract import check
from .newest_profile_summary import wilson
from .publish_2026 import read
from .scope_reconciliation import save


def main():
    rows=read(ROOT/'decisions.json')
    routes=read(ROOT/'draft-routes.json')
    baseline={r['case_id']:r for r in read(PREVIOUS/'decisions.json')}
    panel=read(ROOT/'validation-panel.json')['sample']
    auto=read(ROOT/'automated-adjudication.json')
    manual_path=ROOT/'manual-adjudication.json'
    truth=dict(auto)
    if manual_path.exists():
        for ref,record in read(manual_path).items():
            check(ref in auto and auto[ref]['dois']==record['dois'],'Manual evidence points to another link')
            if auto[ref]['verdict']=='unverified':
                truth[ref]=record
    check(set(truth)=={r['source'] for r in panel},'Adjudication does not match frozen sample')
    save(ROOT/'adjudication.json',truth)
    check(read(ROOT/'inputs-before.json')==read(ROOT/'inputs-after.json'),'Published input fingerprint drift')
    by_stratum={}
    for cohort in sorted({r['stratum'] for r in rows}):
        rr=[r for r in rows if r['stratum']==cohort]
        outcomes=Counter(r['decision'] for r in rr)
        by_stratum[cohort]=dict(cases=len(rr),
            earliest=min(r['published'] for r in rr),latest=max(r['published'] for r in rr),
            prior_proposals=sum(bool(baseline[r['case_id']].get('winner')) for r in rr) if cohort!='fresh_orcid' else None,
            proposed=sum(bool(r['routes']) for r in rr),
            coverage=sum(bool(r['routes']) for r in rr)/len(rr),outcomes=dict(outcomes),
            profile_routes=sum(len(r['routes']) for r in rr),
            bylines=sum(p['size'] for r in rr for p in r['routes']),
            retained_reasons=dict(Counter(r['reason'] for r in rr if r['decision']=='retain')))
    quality={}
    for category in ('all','attach','provisional_merge'):
        subset=[r for r in panel if category=='all' or r['route_kind']==category]
        counts=Counter(truth[r['source']]['verdict'] for r in subset)
        n=counts['verified_match']+counts['verified_nonmatch']
        quality[category]=dict(sample=len(subset),accounts=len({r['case_id'] for r in subset}),
            true=counts['verified_match'],false=counts['verified_nonmatch'],unverified=counts['unverified'],
            adjudicated_precision=counts['verified_match']/n if n else None,
            wilson_95_naive=wilson(counts['verified_match'],n))
    with (ROOT/'cost-ledger.csv').open() as stream:
        costs=list(csv.DictReader(stream))
    check(costs[-1]['status']=='done','Outstanding BigQuery job')
    billed=sum(int(r['billed']) for r in costs if r['status']=='done')
    scan=float(costs[-1]['cumulative_usd'])
    storage=read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    budget=read(ROOT/'budget.json')
    spend=scan+storage
    receipt=dict(billed_bytes=billed,bigquery_read_estimated_usd=scan,
                 temporary_storage_estimated_usd=storage,public_lookup_usd=0,ai_usd=0,publication_usd=0,
                 estimated_pilot_usd=spend,prior_usd=budget['prior_usd'],budget_usd=budget['limit_usd'],
                 estimated_cumulative_usd=spend+budget['prior_usd'],
                 remaining_usd=budget['limit_usd']-budget['prior_usd']-spend)
    destinations=Counter({c:sum(len(r['routes']) for r in rows if r['decision']==c)
                          for c in ('attach','provisional_merge')})
    sample_refs={r['source'] for r in panel}
    check(sample_refs<={r['source'] for r in routes},'Validation includes an unproposed route')
    save(ROOT/'summary.json',dict(strata=by_stratum,quality=quality,
        index=dict(account_blocks=len(rows),index_postings=sum(int(r['positions']) for r in rows),
                   profile_references=sum(int(r['refs']) for r in rows),profile_routes=len(routes),
                   attachment_routes=destinations['attach'],provisional_routes=destinations['provisional_merge'],
                   bylines=sum(p['size'] for p in routes)),
        costs=receipt,unchanged_inputs=True,published=False))
    count=lambda f:(ROOT/f).read_text().count('<details class="case"')
    save(ROOT/'review-reports.json',dict(additions=dict(file='profile-additions.html',examples=count('profile-additions.html')),
          retained=dict(file='retained-or-rejected.html',examples=count('retained-or-rejected.html')),
          outcomes=dict(Counter(r['decision'] for r in rows)),costs=receipt))
    print(by_stratum,quality,receipt)


if __name__=='__main__':
    os.umask(0o077)
    main()
