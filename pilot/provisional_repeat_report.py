"""Validate and archive the unpublished follow-up and render both decision reports."""
import argparse
import os

from .extract import check
from .provisional_repeat import BASELINE, ROOT
from .provisional_scale_report import EXPLANATIONS, make_reports, one, receipts
from .publish_2026 import read
from .scope_reconciliation import save


def summarize():
    cohort=one(ROOT,'14inventory_audit')
    attachments=one(ROOT,'29established_audit')
    merged=one(ROOT,'41merge_audit')
    splits=one(ROOT,'55split_audit')
    draft=one(ROOT,'44draft_totals')
    redirects=one(ROOT,'54redirect_audit')
    proof=one(ROOT,'57hold_and_keys_audit')
    changes=one(ROOT,'58decision_count')
    base=read(BASELINE/'release.json')['manifest']
    merge_integrity=one(ROOT,'65merge_integrity')
    rewiring=one(ROOT,'66retargeted_redirects')
    earlier_decline=one(ROOT,'67prior_decline')
    check(merge_integrity['merged_profiles']==merged['accepted_merges'] and merge_integrity['invalid']==0
          and rewiring['prior_redirects']==base['profile_redirects']
          and earlier_decline['positions']==earlier_decline['still_provisional']==1,
          'Merged membership, inherited redirects, or the earlier duplicate decision changed unexpectedly')
    check(not any((merged['invalid'],splits['invalid'],draft['invalid'],draft['changed_established_refs'],
              redirects['invalid'],redirects['duplicate_refs'],proof['missing_exact_keys'],proof['changed_assigned_holds'],
              changes['invalid'])),'The draft failed an integrity gate')
    check(draft['bylines']==proof['bylines']==cohort['positions']==base['authorships']
          and draft['unchanged_linked_holds']==cohort['assigned_holds']==base['existing_assigned_holds']
          and redirects['redirects']==base['profile_redirects']+redirects['new_redirects'],
          'Draft held positions, redirect totals or scope do not reconcile')
    check(changes['attachments']==attachments['attachments'] and changes['merged_bylines']==merged['moved_bylines']
          and changes['delta_bylines']==draft['changed_references']==changes['attachments']+changes['merged_bylines']
          and draft['provisional_bylines']==cohort['provisional']-attachments['attachments']
          and draft['provisional_profiles']==cohort['provisional_profiles']-redirects['new_redirects'],
          'Attachment, merge and lineage totals do not reconcile')
    check(attachments['unique_candidate_proposals']==attachments['attachments']+attachments['duplicate_guard_rejections']
          +attachments['multi_destination_deferrals'],'Established decision funnel does not reconcile')
    return dict(state='audited_unpublished',inventory=cohort,attachments=attachments,merges=merged,splits=splits,
                draft=draft,redirects=redirects|rewiring,proof=proof|earlier_decline,changes=changes,merge_integrity=merge_integrity)


def write_projection():
    refs={row['stage']:row['table'].replace(':','.',1) for row in read(ROOT/'temporary-tables.json')}
    baseline=read(BASELINE/'release.json')['dataset'].replace(':','.',1)
    reasons='\n'.join(f"WHEN '{reason}' THEN '{message}'" for reason,message in EXPLANATIONS.items())
    sql=f"""SELECT a.work_id,a.source_updated_at,a.author_offset,COALESCE(e.profile_ref,m.profile_ref,a.profile_ref) AS profile_ref,
       IF(e.w IS NULL,a.profile_state,'grouped') AS profile_state,
       COALESCE(e.reason_code,m.reason_code,a.reason_code) AS reason_code,
       CASE WHEN e.w IS NOT NULL THEN TO_JSON(e) WHEN m.w IS NOT NULL THEN TO_JSON(m) ELSE a.evidence END AS evidence,
       CASE COALESCE(e.reason_code,m.reason_code) {reasons} ELSE a.explanation END AS explanation
FROM `{baseline}.authorship_assignments` a
LEFT JOIN `{refs['28established_delta_temp']}` e ON a.work_id=CONCAT('https://openalex.org/W',CAST(e.w AS STRING))
 AND a.author_offset=e.k AND a.source_updated_at=e.ts
LEFT JOIN `{refs['40merge_delta_temp']}` m ON a.work_id=CONCAT('https://openalex.org/W',CAST(m.w AS STRING))
 AND a.author_offset=m.k AND a.source_updated_at=m.ts AND m.previous_ref!=m.profile_ref
"""
    redirects=f"""SELECT a.previous_ref,COALESCE(n.profile_ref,a.profile_ref) AS profile_ref,a.evidence_json
FROM `{baseline}.profile_redirects` a
LEFT JOIN `{refs['45new_redirects_temp']}` n ON a.profile_ref=n.previous_ref
UNION ALL
SELECT previous_ref,profile_ref,TO_JSON_STRING(STRUCT('provisional_repeat_v1' AS review_policy,moved_bylines)) AS evidence_json
FROM `{refs['45new_redirects_temp']}`
"""
    for name,value in (('draft_assignments.sql',sql),('draft_redirects.sql',redirects)):
        path=ROOT/name
        if path.exists():
            check(path.read_text()==value,'Reviewed projection changed')
        else:
            path.write_text(value)


def archive(summary):
    from .recheck_seed_archive import archive as pack

    changed=summary['changes']['delta_bylines']
    if changed:
        pack(ROOT,stage='59archive_temp',audit_stage='60archive_audit',positions=changed,approved=changed,
             page_size=384)
    lineage=summary['redirects']['new_redirects']+summary['splits']['split_profiles']
    if lineage:
        pack(ROOT,stage='63lineage_archive_temp',audit_stage='64lineage_archive_audit',positions=lineage,
             approved=lineage,page_size=256,archive_name='lineage-archive',record_counter=len)


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',action='store_true')
    args=parser.parse_args()
    summary=summarize()
    if args.archive:
        archive(summary)
        return
    cost=receipts(ROOT)
    prior=read(BASELINE/'cost-summary.json')['cumulative_estimated_usd']
    cost.update(prior_usd=prior,cumulative_usd=prior+cost['total_usd'],remaining_usd=cost['limit_usd']-prior-cost['total_usd'])
    check(cost['remaining_usd']>=0,'Cumulative budget exceeded')
    write_projection()
    make_reports(ROOT,summary)
    save(ROOT/'summary.json',summary|dict(cost=cost))
    print(read(ROOT/'summary.json'),flush=True)


if __name__=='__main__':
    main()
