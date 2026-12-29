CREATE TEMP TABLE eq_routes AS
SELECT previous_ref,d.provisional_survivor AS target,FALSE AS established,d.explanation,d.provisional_survivor AS subgroup
FROM eq_cross_draft d CROSS JOIN UNNEST(d.previous_refs) previous_ref WHERE previous_ref!=d.provisional_survivor
