CREATE TEMP TABLE hold_review_decisions AS
WITH assessed AS (
 SELECT p.*,c.* EXCEPT(profile_ref),n.forms,n.name_state,n.operations,n.left_witness,n.right_witness,
    ARRAY_CONCAT(
      IF(p.explicit_case OR p.historic_orcid_case,['explicit_identity_or_orcid_case'],[]),
      IF(c.different_member_accounts>0 OR c.distinct_reported_accounts>1,['different_valid_orcids'],[]),
      IF(n.name_state='incompatible',['incompatible_full_names'],[]),
      IF(p.historic_repeated OR c.repeated_work_positions>0 OR c.same_name_positions>0,['repeated_author_positions'],[]),
      IF(p.historic_duplicate_doi OR c.duplicate_doi_works>0,['duplicate_work_doi'],[]),
      IF(c.matched_members!=p.held_bylines OR c.missing_exact_keys>0
         OR c.archive_links!=COALESCE(p.indexed_records,0) OR c.missing_archive_links>0,['missing_exact_evidence'],[]),
      IF(p.historic_missing_names OR c.missing_current_names>0
         OR p.account IS NULL OR n.name_state IS NULL,['missing_name_or_account_evidence'],[]),
      IF(p.historical_names>c.current_block_count,['historical_name_evidence_incomplete'],[]),
      IF(n.name_state='search_limit',['name_comparison_limit'],[]),
      IF(n.name_state='uncertain',['name_compatibility_unresolved'],[])
    ) AS blockers
 FROM hold_profiles p JOIN hold_evidence_checks c USING(profile_ref)
 LEFT JOIN hold_name_decisions n USING(profile_ref)
)
SELECT *,
 CASE WHEN ARRAY_LENGTH(blockers)>0 THEN blockers[OFFSET(0)]
      WHEN reason_code='hold_pending_indexed_doi_review' THEN 'release_retraction_index_only'
      ELSE 'release_compatible_name_variants' END AS decision,
 ARRAY_LENGTH(blockers)=0 AS release_hold
FROM assessed
