CREATE TEMP TABLE eq_routes AS
SELECT previous_ref,COALESCE(d.established_ref,d.provisional_survivor) AS target,
 d.established_ref IS NOT NULL AS established,d.explanation,d.provisional_survivor AS subgroup
FROM `__DRAFT__` d CROSS JOIN UNNEST(d.previous_refs) previous_ref
WHERE previous_ref!=COALESCE(d.established_ref,d.provisional_survivor)
