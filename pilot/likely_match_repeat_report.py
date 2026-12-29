"""Reconcile and report the unpublished pass on competing likely-match routes."""
import argparse
import os

from .extract import check
from .likely_match_repeat import PUBLISHED, ROOT
from .likely_match_scale_archive import archive
from .likely_match_scale_report import STAGES, render, table
from .publish_2026 import read
from .scope_reconciliation import save


def reconcile(*, root=ROOT, publication=PUBLISHED, check_frame=None):
    stages=STAGES|dict(frame='16scope_check',paths='66path_audit',path_integrity='67path_integrity')
    state={label:{k:int(v) for k,v in table(stage,root)[0].items()} for label,stage in stages.items()}
    snapshot=state['census']
    explanations=state['explanations']
    redirect=state['redirects']
    routes=state['routes']
    baseline=read(publication/'release.json')['manifest']
    previous=baseline['established_profiles']+baseline['provisional_profiles']
    net=previous-snapshot['active_profiles']
    if check_frame is None:
        check(state['frame']['deferred_before']==25800873 and
              state['frame']['deferred_before']==state['frame']['still_active'],'The recheck omitted a deferred profile')
    else:
        check_frame(state['frame'],baseline)
    check(net==redirect['retired_profiles']-redirect['created_profiles'],
          'The net catalog change does not match the retained and redirected references')
    check(snapshot['active_profiles']==snapshot['established_profiles']+snapshot['provisional_profiles']
          and snapshot['bylines']==baseline['authorships']==state['positions']['positions']
          ==state['positions']['unique_positions'] and snapshot['merged_nodes']==routes['nodes'],
          'The draft lost or duplicated a profile or exact byline')
    check(explanations['original_holds']==explanations['holds_lifted']==baseline['existing_assigned_holds']
          and not (explanations['missing_moved_explanations']+explanations['missing_hold_explanations']),
          'Hold state or final explanations differ from the approved policy')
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
    paths=state['paths']
    check(paths['direct_routes']+paths['indirect_routes']==net
          and paths['focal_profiles_retired']+paths['nonfocal_profiles_retired']==net
          and not paths['malformed'] and not state['path_integrity']['missing_link_steps'],
          'A proposed group lost an exact link to its survivor')
    check(read(root/'inputs-before.json')==read(root/'inputs-after.json'),'A baseline pin changed')
    cost=read(root/'cost-summary.json')
    result=dict(baseline=baseline['release_id'],published=False,prior_profiles=previous,
               net_profiles_retired=net,**state,cost=cost)
    save(root/'summary.json',result)
    render(result,root=root)
    return result


def main(*, root=ROOT, publication=PUBLISHED, check_frame=None):
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',action='store_true')
    args=parser.parse_args()
    summary=reconcile(root=root,publication=publication,check_frame=check_frame)
    if args.archive:
        archive('60transport_temp','profile-route-draft',summary['routes']['nodes'],root=root)
        save(root/'replay-contract.json',dict(baseline=summary['baseline'],
            profile_routes='Apply each archived source directly to its surviving target.',
            final_explanations='Use the archived final explanation for moved bylines. Retain the prior explanation elsewhere.',
            redirects='Preserve historical redirect sources and resolve their destinations through the archived routes.',
            evidence='Use the exact work-version witness, original witness profile and path references; timestamps are integer UTC microseconds.',
            target_states='Apply the archived target status to moved bylines. Retain the prior status elsewhere.'))


if __name__=='__main__':
    main()
