"""Reconcile both subgroup cohorts and produce the standard private reports."""
import argparse
import csv
import os
from pathlib import Path

from . import account_index_scale_archive as archive
from . import account_index_scale_report as report
from .account_subgroups import ROOT, SCALE_BASE, SCALE_ROOT
from .extract import PROJECT, check
from .publish_2026 import read
from .publish_replay import write_sql
from .scope_reconciliation import save


def main(root=ROOT):
    report.ROOT=root
    before=report.singleton('12corpus_audit')
    route=report.singleton('29route_audit')
    membership=report.singleton('30membership_audit')
    overlay=report.singleton('31overlay_audit')
    coverage=report.singleton('32account_coverage')
    redirects=report.singleton('38redirect_audit')
    panels=report.result('14panel_audit')
    gates=report.result('19gate_audit')
    decisions=report.result('28decisions_audit')
    cohort=report.result('40cohort_routes')
    check(coverage['expected']==coverage['scored_rows']==coverage['scored_accounts']
          and not (coverage['unexpected'] or coverage['internal_errors']),'Account scoring audit failed')
    check(not any(route[k] for k in ('invalid_route','invalid_state','protected_moves','invalid_proof'))
          and route['routes']==route['distinct_sources']
          and sum(int(c['routes']) for c in cohort)==route['routes']
          and sum(int(c['moved']) for c in cohort)==route['moved'],'Draft route totals differ')
    check(membership['participating_bylines']==membership['expected_positions'] and not any(
          membership[k] for k in ('work_conflicts','doi_conflicts','account_conflicts')),'Membership audit failed')
    check(overlay['positions']==before['positions'] and overlay['held']==before['held']
          and overlay['moved']==route['moved'] and overlay['grouped']==before['grouped']+route['established_moves']
          and overlay['provisional']==before['provisional']-route['established_moves']
          and not any(overlay[k] for k in ('protected_moves','correction_error','missing_reference')),
          'Draft overlay audit failed')
    check(not (redirects['retiring_refs_already_historical'] or redirects['potential_cycle']),
          'Existing redirect references would become ambiguous')
    check(read(root/'inputs-before.json')==read(root/'inputs-after.json'),'Published input fingerprint drift')
    years=report.result('39year_coverage')
    check([int(y['publication_year']) for y in years]==list(range(2026,2013,-1))
          and sum(int(y['bylines']) for y in years)==overlay['positions']
          and sum(int(y['proposed_route_bylines']) for y in years)==route['moved'],'Yearly counts differ from the overlay')
    for p in panels:
        active=[g for g in gates if g['cohort']==p['cohort']]
        scored=sum(int(g['accounts']) for g in active if g['status']=='score')
        check(sum(int(g['accounts']) for g in active)==int(p['accounts']) and
              sum(int(d['accounts']) for d in decisions if d['cohort']==p['cohort'])==scored,
              'Cohort missing results')

    archive_info=read(root/'archive-receipt.json')
    check(archive_info['rows']==route['routes'] and archive_info['moved_bylines']==route['moved'],'Archive mismatch')
    with (root/'cost-ledger.csv').open() as stream:
        costs=list(csv.DictReader(stream))
    check(costs[-1]['status']=='done','Outstanding BigQuery job')
    billed=sum(int(r['billed']) for r in costs if r['status']=='done')
    scan=float(costs[-1]['cumulative_usd'])
    storage=read(root/'temporary-storage.json')['estimated_usd_through_expiry']
    budget=read(root/'budget.json')
    receipt=dict(billed_bytes=billed,bigquery_read_estimated_usd=scan,
                 temporary_storage_estimated_usd=storage,ai_usd=0,publication_usd=0,
                 estimated_run_usd=scan+storage,prior_usd=budget['prior_usd'],budget_usd=budget['limit_usd'],
                 estimated_cumulative_usd=scan+storage+budget['prior_usd'],
                 remaining_usd=budget['limit_usd']-budget['prior_usd']-scan-storage)
    if root==SCALE_ROOT:
        check((root/'sql/23subgroup_udf.sql').read_bytes()==(ROOT/'sql/23subgroup_udf.sql').read_bytes(),
              'Scaled subgroup rules differ from the pilot')
        baseline=read(SCALE_BASE/'release.json')['manifest']['release_id']
        projection=(Path(__file__).with_name('account_index_scale_sql')/'assignment_overlay.template').read_text()
        projection=projection.replace('__BASE__',f'{PROJECT}.{baseline}').replace('__ROUTES__','indexed_routes').replace(
            'compatible_indexed_orcid_complete_link_v1','compatible_indexed_orcid_subgroup_scale_v1')
        projection=projection.replace('provisional group','compatible provisional subgroup')
        write_sql(root/'sql','draft_assignment_projection',projection)
    description=('Compatible ORCID subgroups from the remaining complete-link deferrals.' if root==SCALE_ROOT else
                 'Compatible ORCID subgroups from the complete bounded cohort and a bridge pilot.')
    reports=report.render(description)
    save(root/'review-reports.json',dict(reports=reports,route_totals=route,cohorts=cohort,costs=receipt))
    save(root/'summary.json',dict(before=before,panel=panels,gates=gates,decisions=decisions,cohorts=cohort,coverage=coverage,
        routes=route,membership=membership,after_draft=overlay,redirects=redirects,by_year=years,costs=receipt,
        archive=archive_info,unchanged_inputs=True,published=False))
    print(route,cohort,receipt)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',action='store_true',help='Archive the audited draft routes before rendering')
    parser.add_argument('--scale-bridges',action='store_true')
    args=parser.parse_args()
    root=SCALE_ROOT if args.scale_bridges else ROOT
    if args.archive:
        archive.ROOT=root
        archive.main()
    main(root)
