"""Reconcile private pilot results, independent checks and charges."""
from collections import Counter
import csv
from math import sqrt
import os

from .extract import check
from .newest_profile_pilot import ROOT
from .newest_profile_score import load_truth
from .publish_2026 import read
from .scope_reconciliation import save


def wilson(good, total):
    if not total:
        return None
    z = 1.959964
    center = (good/total + z*z/(2*total))/(1+z*z/total)
    radius = z*sqrt((good/total)*(1-good/total)/total + z*z/(4*total*total))/(1+z*z/total)
    return [max(0,center-radius),min(1,center+radius)]


def main():
    decisions=read(ROOT/'decisions.json')
    truth=load_truth()
    sources=read(ROOT/'public-validation-evidence.json')
    rows=[r for r in decisions if r.get('winner')]
    check(set(truth)=={r['case_id'] for r in rows},'Independent results do not cover the proposal set')
    check(len(decisions)==len({r['case_id'] for r in decisions}), 'Duplicated case')
    refs=[ref for r in rows if r['stratum']!='masked_orcid' for ref in (r['source'],r['winner']['ref'])]
    check(len(refs)==len(set(refs)),'Overlapping routes')
    check(read(ROOT/'inputs-before.json')==read(ROOT/'inputs-after.json'),'Input fingerprint changed')
    summary={}
    for s in sorted({r['stratum'] for r in decisions}):
        section=[r for r in decisions if r['stratum']==s]
        accepted=[r for r in section if r.get('winner')]
        counts=Counter(truth[r['case_id']]['verdict'] for r in accepted)
        confirmed=counts['verified_match']
        rejected=counts['verified_nonmatch']
        summary[s]=dict(cases=len(section), earliest=min(r['focal']['published'] for r in section),
             latest=max(r['focal']['published'] for r in section), proposed=len(accepted),
             coverage=len(accepted)/len(section), outcomes=dict(Counter(r['decision'] for r in section)),
             retained_reasons=dict(Counter(r['reason'] for r in section if r['decision']=='retain')),
             comparison_reasons=dict(Counter(c['reason'] for r in section for c in r['comparisons'])),
             independent=dict(counts), precision_adjudicated=confirmed/(confirmed+rejected) if confirmed+rejected else None,
             precision_interval_95=wilson(confirmed,confirmed+rejected),
             original_refs_recovered=sum(r['winner']['ref']==r['source'] for r in accepted) if s=='masked_orcid' else None)
    with (ROOT/'cost-ledger.csv').open() as stream:
        costs=list(csv.DictReader(stream))
    check(costs[-1]['status']=='done','Outstanding BigQuery job')
    billed=sum(int(r['billed']) for r in costs if r['status']=='done')
    scan=float(costs[-1]['cumulative_usd'])
    storage=read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    receipt=dict(billed_bytes=billed,bigquery_read_estimated_usd=scan,
                 temporary_storage_estimated_usd=storage,public_lookup_usd=0,ai_usd=0,publication_usd=0,
                 estimated_total_usd=scan+storage,budget_usd=150,remaining_usd=150-scan-storage)
    live=[r for r in rows if r['stratum']!='masked_orcid']
    real_counts=Counter(truth[r['case_id']]['verdict'] for r in live)
    assessed=real_counts['verified_match']+real_counts['verified_nonmatch']
    production=dict(cases=sum(r['stratum']!='masked_orcid' for r in decisions),
        proposals=len(live),adjudication=dict(real_counts),precision_95_wilson=wilson(real_counts['verified_match'],assessed))
    save(ROOT/'summary.json',dict(strata=summary,costs=receipt,non_control=production,
         independent_reasons=dict(Counter(x['reason'] for x in truth.values())),
         public_dois_resolved=len(sources['doi_evidence']),registry_owner_records=len(sources['owner_works']),
         unchanged_published_inputs=True, outputs_published=False))
    count=lambda file:(ROOT/file).read_text().count('<details class="case"')
    save(ROOT/'review-reports.json',dict(additions=dict(file='profile-additions.html',examples=count('profile-additions.html')),
          retained=dict(file='retained-or-rejected.html',examples=count('retained-or-rejected.html')),
          outcomes=dict(Counter(r['decision'] for r in decisions)),costs=receipt))
    print(summary,receipt)


if __name__=='__main__':
    os.umask(0o077)
    main()
