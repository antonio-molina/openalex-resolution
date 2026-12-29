SELECT COUNTIF(accepted) AS routes,SUM(IF(accepted,bylines,0)) AS attached_bylines,
 COUNTIF(NOT accepted) AS joint_blocks,
 (SELECT COUNT(*) FROM (SELECT previous_ref FROM eq_candidates GROUP BY previous_ref HAVING COUNT(*)>1)) AS competing_sources,
 COUNTIF(accepted AND (ARRAY_LENGTH(source_witnesses)=0 OR ARRAY_LENGTH(target_witnesses)=0 OR
  (family='history' AND (ARRAY_LENGTH(target_witnesses)!=2 OR
   target_witnesses[SAFE_OFFSET(0)].paper=target_witnesses[SAFE_OFFSET(1)].paper)))) AS invalid,
 COUNTIF(accepted AND family='orcid') AS account_routes,
 COUNTIF(accepted AND family='seed') AS seed_routes,
 COUNTIF(accepted AND family='history') AS cross_id_routes
FROM eq_direct_draft
