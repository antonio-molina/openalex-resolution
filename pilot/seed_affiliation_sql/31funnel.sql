WITH by_target AS (
 SELECT w,k,COUNT(*) AS candidates FROM p2_hits GROUP BY w,k
), raw_affiliation_lookup AS (
 SELECT DISTINCT a.seed,a.affiliation_key FROM p2_anchor_evidence a
)
SELECT 'targets_with_existing_seed_profile' AS gate,IFNULL(SUM(targets),0) AS positions FROM p2_seeds
UNION ALL SELECT 'eligible_targets_with_existing_seed_profile',IFNULL(SUM(eligible_targets),0) FROM p2_seeds
UNION ALL SELECT 'targets_on_guarded_historical_works',COUNT(*) FROM p2_inventory i
 JOIN p2_seeds s USING(seed) JOIN p2_version_guards v USING(w)
 WHERE i.profile_state='unresolved' AND i.gate='eligible' AND s.eligible_anchors>0
UNION ALL SELECT 'targets_with_usable_raw_affiliation',COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k)))
 FROM p2_aff WHERE profile_state='unresolved'
UNION ALL SELECT 'targets_with_seed_and_matching_raw_affiliation',COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k)))
 FROM p2_aff JOIN raw_affiliation_lookup USING(seed,affiliation_key) WHERE profile_state='unresolved'
UNION ALL SELECT 'targets_with_name_and_affiliation_match',COUNT(*) FROM by_target
UNION ALL SELECT 'targets_with_competing_profiles',COUNTIF(candidates>1) FROM by_target
UNION ALL SELECT 'targets_with_unique_match',COUNT(*) FROM p2_unique
UNION ALL SELECT 'targets_blocked_by_duplicate_work_or_doi',COUNT(*) FROM p2_duplicate_guards
UNION ALL SELECT 'targets_proposed_for_attachment',COUNT(*) FROM p2_delta
