WITH clusters AS (
 SELECT profile_ref,ANY_VALUE(orcid) AS orcid,COUNT(DISTINCT orcid) AS accounts,
 COUNT(*) AS n,COUNT(DISTINCT work_num) AS works,COUNT(DISTINCT doi) AS dois,
 LOGICAL_OR(is_new) AS new_group,LOGICAL_AND(is_new) AS all_new
 FROM update_delta_rows GROUP BY profile_ref
), account_targets AS (
 SELECT orcid,COUNT(*) AS refs FROM clusters GROUP BY orcid
), overlaps AS (
 SELECT COUNT(*) AS n FROM clusters c
 JOIN `singular-ally-404614.openalex_resolution_sept26_replay_2014_2026_v1.author_profiles` a
 ON a.profile_ref=c.profile_ref WHERE c.new_group
), exact_check AS (
 SELECT COUNTIF(e.w IS NULL OR TO_HEX(e.profile) IS DISTINCT FROM d.profile_ref) AS wrong_anchors
 FROM update_delta_rows d LEFT JOIN prior_exact_recheck e ON e.w=d.work_num AND e.k=d.author_offset
 WHERE d.reason_code='existing_exact_orcid_name'
)
SELECT COUNT(*) AS exported,
 (SELECT COUNT(*) FROM update_delta) AS proposed,
 COUNT(DISTINCT TO_JSON_STRING(STRUCT(work_num,source_updated_at,author_offset))) AS unique_positions,
 COUNT(DISTINCT previous_profile_ref) AS distinct_previous_refs,
 COUNTIF(previous_profile_state IS DISTINCT FROM 'unresolved'
         OR previous_profile_ref IS NULL OR previous_profile_ref=profile_ref) AS invalid_previous_state,
 COUNTIF(doi IS NULL OR raw_name IS NULL OR TRIM(raw_name)=''
      OR canonical_name IS NULL OR TRIM(canonical_name)=''
      OR orcid IS NULL OR reason_code IS NULL OR profile_ref IS NULL OR name_operation IS NULL) AS missing_explanation_evidence,
 (SELECT COUNTIF(accounts!=1 OR new_group!=all_new OR n!=works OR n!=dois OR (new_group AND n<2)) FROM clusters) AS bad_groups,
 (SELECT COUNTIF(refs!=1) FROM account_targets) AS split_accounts,
 (SELECT n FROM overlaps) AS new_ref_collisions,
 (SELECT wrong_anchors FROM exact_check) AS wrong_exact_references,
 (SELECT COUNT(*) FROM update_delta d JOIN update_occurrences o ON o.w=d.w AND o.k=d.k
  WHERE o.status!='eligible_occurrence' OR o.account!=d.account) AS guard_violations,
 (SELECT COUNTIF(new_group) FROM clusters) AS new_profiles,
 COUNTIF(is_new) AS newly_clustered_positions,
 COUNTIF(NOT is_new) AS existing_profile_attachments,
 (SELECT COUNTIF(NOT new_group) FROM clusters) AS existing_profiles_touched
FROM update_delta_rows
