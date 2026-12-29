WITH member_keys AS (
 SELECT ref FROM corrected_clusters CROSS JOIN UNNEST(members) ref WHERE NOT ref_collision
), route_stats AS (
 SELECT COUNT(*) AS redirects_added,COUNT(DISTINCT previous_ref) AS unique_sources,
  SUM(prior_bylines) AS moved_bylines,SUM(IF(NOT was_established,prior_bylines,0)) AS newly_grouped_bylines,
  COUNTIF(was_established) AS retired_established,COUNTIF(NOT was_established) AS retired_provisional,
  COUNTIF(rule IS NULL OR proof_json IS NULL) AS missing_proof
 FROM corrected_routes
)
SELECT s.*,(SELECT COUNT(*)-COUNT(DISTINCT ref) FROM member_keys) AS duplicated_members,
 (SELECT COUNT(*) FROM corrected_routes r JOIN corrected_routes q ON q.previous_ref=r.survivor) AS redirect_chain_error,
 (SELECT COUNT(*) FROM corrected_routes r JOIN corrected_profile_evidence p ON p.profile_ref=r.previous_ref
   WHERE p.manually_separate OR p.explicit_case OR p.explicit_positions>0 OR (p.held>0 AND NOT p.cleared)) AS protected_moves,
 (SELECT COUNT(*) FROM corrected_profile_delta WHERE ARRAY_LENGTH(effective_orcids)>1) AS multi_account_clusters,
 (SELECT COUNT(*) FROM corrected_clusters WHERE ref_collision) AS rejected_ref_collisions,
 (SELECT COUNT(*) FROM corrected_profile_delta) AS accepted_clusters,
 (SELECT COUNTIF(promoted) FROM corrected_profile_delta) AS new_established_profiles,
 (SELECT SUM(input_profiles-1) FROM corrected_profile_delta) AS eliminated_profile_count,
 (SELECT COUNT(*) FROM corrected_profile_delta WHERE priority=2) AS account_clusters,
 (SELECT COUNT(*) FROM corrected_profile_delta WHERE priority=1) AS generic_clusters
FROM route_stats s
