CREATE TEMP TABLE rule_requests AS
WITH lists AS (
 SELECT w,k,y,ARRAY_AGG(STRUCT(exact_full_name,compatible_full_name,same_valid_raw_account,
    raw_affiliation_match,catalog_affiliation_match,comparable_peer_bylines,shared_rare_collaborators)
   ORDER BY profile LIMIT 12) AS features,
 COUNT(*) AS candidate_total,COUNTIF(shadow_context_rule) AS heuristic_candidates
 FROM rule_context_features
 WHERE NOT seed_requires_corroboration OR compatible_full_name OR raw_affiliation_match
    OR catalog_affiliation_match OR IFNULL(shared_rare_collaborators>0,FALSE)
 GROUP BY w,k,y
)
SELECT w,k,y,candidate_total,heuristic_candidates,ARRAY_LENGTH(features) AS candidate_count,
 SHA256(TO_JSON_STRING(features)) AS fingerprint
FROM lists
