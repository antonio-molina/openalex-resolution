"""Reconcile paired coverage, evidence quality, and the two private reports."""
from collections import Counter, defaultdict
from math import sqrt

from .established_retrieval_large import ROOT
from .established_retrieval_large_truth import ADDED, CONTROL
from .established_retrieval_report import card
from .established_retrieval_truth import inputs, position
from .extract import check
from .orcid_misalignment_evidence import clean_doi
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_review_html import write_report

BLOCKED = {'conflicting_public_identifiers','verified_mismatch'}


def precision(rows):
    counts=Counter(r['verdict'] for r in rows)
    correct=counts['verified_match']
    wrong=counts['verified_mismatch']
    n=len(rows)
    return dict(reviewed=n,verified_matches=correct,verified_mismatches=wrong,
                publisher_supported_matches=counts['publisher_supported_match'],
                conflicting_public_identifiers=counts['conflicting_public_identifiers'],
                inconclusive=counts['unverified'],verified_subset_precision=correct/(correct+wrong) if correct+wrong else None,
                full_panel_precision_bounds=[correct/n,(n-wrong)/n] if n else None)


def weighted(strata):
    population=sum(s['population'] for s in strata)
    def rate(key):
        return sum(s['population']*s[key]/s['sampled'] for s in strata)/population
    added=rate('additions')
    variance=sum((s['population']/population)**2 * (s['additions']/s['sampled']) *
                 (1-s['additions']/s['sampled']) / (s['sampled']-1) for s in strata)
    margin=1.96*sqrt(variance)
    return dict(population=population,baseline=rate('baseline'),gross_treatment=rate('baseline')+added,
                incremental=added,incremental_after_public_conflicts=rate('additions')-rate('blocked'),
                incremental_approximate_95_ci=[max(0,added-margin),min(1,added+margin)])


def select(rows,limit):
    strata=defaultdict(list)
    for row in rows:
        strata[row['result'],row['account_stratum'],row['period']].append(row)
    for group in strata.values():
        group.sort(key=lambda c:(c['sample_rank'], c['w'], c['k']))
    keys=sorted(strata)
    return [strata[k][i] for i in range(max(map(len,strata.values()),default=0)) for k in keys
            if i<len(strata[k])][:limit]


def main():
    cases,evidence=inputs(ROOT)
    validation=read(ROOT/'independent-truth.json')
    truth={tuple(r['key']):r for r in validation['decisions']}
    row_index={position(c):c for c in cases}
    manual_file=ROOT/'manual-verification.json'
    for label in read(manual_file) if manual_file.exists() else ():
        key=tuple(label['key'])
        case=row_index[key]
        destination=case['best']['target']
        evidence_dois={clean_doi(evidence[position(w)]['doi']) for w in case['best']['witnesses']}
        check(case['result']==ADDED and destination==label['target'] and
              clean_doi(evidence[key]['doi'])==label['incoming_doi'] and label['witness_doi'] in evidence_dois
              and truth[key]['verdict'] in ('unverified','publisher_supported_match','verified_match'),
              'The manual public evidence does not cover the exact proposal')
        truth[key]=dict(truth[key],**{k:label[k] for k in ('verdict','reason','sources')},manual_verification=True)
    save(ROOT/'verification-results.json',list(truth.values()))
    census=read(ROOT/'results/12frame.json')
    audit={k:int(v) for k,v in read(ROOT/'results/28decision_audit.json')[0].items()}
    check(len(cases)==len({position(c) for c in cases})==3600==audit['positions']==audit['unique_positions'] and
          not (audit['invalid_additions'] or audit['invalid_controls']),'Byline or identity audit failed')
    additions=[c for c in cases if c['result']==ADDED]
    base=[c for c in cases if c['result']==CONTROL]
    check(len(additions)==audit['added'] and all(position(c) in truth for c in additions),
          'The independent verification panel missed proposed additions')
    flags=[c for c in additions if truth[position(c)]['verdict'] in BLOCKED]
    control_flags=[c for c in base if position(c) in truth and truth[position(c)]['verdict'] in BLOCKED]
    flagged_control_keys={position(c) for c in control_flags}
    carried=[c for c in base if position(c) not in flagged_control_keys]
    verified_control=[r for r in truth.values() if r['arm']==CONTROL]
    verified_new=[r for r in truth.values() if r['arm']==ADDED]
    strata=[]
    for h in census:
        group=[c for c in cases if c['period']==h['period'] and c['account_stratum']==h['account_stratum']]
        baseline=sum(c['result']==CONTROL for c in group)
        check(len(group)==int(h['sampled'])==int(h['distinct_positions']) and baseline==int(h['control_additions']),
              'The strata no longer reconcile to the unchanged comparator')
        strata.append(dict(period=h['period'],account_stratum=h['account_stratum'],population=int(h['population']),
                           sampled=len(group),baseline=baseline,additions=sum(c['result']==ADDED for c in group),
                           blocked=sum(c['result']==ADDED and truth[position(c)]['verdict'] in BLOCKED for c in group),
                           retrieved=sum(c['candidate_count']>0 for c in group),
                           sought=sum(c['result']!=CONTROL for c in group)))
    check(sum(h['population'] for h in strata)==77462475,'The population did not exclude exactly 1,000 old bylines')
    accepted=[c for c in additions if truth[position(c)]['verdict'] not in BLOCKED]
    panel_a=select(accepted,100)
    panel_a+=select(carried,100-len(panel_a))
    panel_b=[dict(c,result='public_identity_conflict') for c in flags]
    panel_b.extend(dict(c,result='public_identity_conflict',best=dict(target=c['control_ref'],
                        witnesses=[c['control_witness']] if c['control_witness'] else []))
                   for c in control_flags)
    panel_b+=select([c for c in cases if c['result'] not in (ADDED,CONTROL) and position(c) in evidence],100-len(panel_b))
    def body(c):
        return card(c,evidence[position(c)],evidence,truth.get(position(c)))
    write_report(ROOT/'profile-additions.html','Proposed additions to established profiles',
                 'Shows additional proposals and examples from the unchanged control. Independent verification is shown per case.',
                 [body(c) for c in panel_a])
    write_report(ROOT/'retained-or-rejected.html','Retained bylines and blocked proposals',
                 'Shows public identifier conflicts first, followed by examples of bylines retained by the retrieval and identity checks.',
                 [body(c) for c in panel_b])
    missing=[s for s in strata if s['account_stratum']=='no_usable_orcid']
    groups=dict(
        full=weighted(strata),no_usable_orcid=weighted(missing),
        missing_sample_size=sum(s['sampled'] for s in missing),
        missing_baseline=sum(s['baseline'] for s in missing),missing_additions=sum(s['additions'] for s in missing),
        missing_blocked=sum(s['blocked'] for s in missing))
    cost=read(ROOT/'cost-summary.json')
    report=dict(sample=len(cases),unchanged_newly_established=len(base),
        treatment_newly_established=len(base)+len(additions),additional_proposals=len(additions),
        externally_blocked_additions=len(flags),externally_blocked_sampled_control=len(control_flags),
        additional_remaining_proposals=len(accepted),treatment_after_public_review=len(carried)+len(accepted),
        additional_by_rule=dict(Counter(c['best']['rule'] for c in additions)),
        strata=strata,coverage=groups,decision_counts=dict(Counter(c['result'] for c in cases)),audit=audit,
        precision=dict(incremental=precision(verified_new),incremental_no_usable_orcid=precision(
            [x for x in verified_new if x['without_orcid']]),unchanged_sample=precision(verified_control)),
        independent_metadata_coverage=validation['coverage'],cost=cost,published=False)
    save(ROOT/'summary.json',report)
    save(ROOT/'review-reports.json',dict(reports={
        'profile-additions.html':dict(total=len(carried)+len(accepted),examples=len(panel_a)),
        'retained-or-rejected.html':dict(total=len(cases)-len(carried)-len(accepted),examples=len(panel_b))},
        decision_counts=report['decision_counts'],cost=cost))
    print(report,flush=True)


if __name__ == '__main__':
    main()
