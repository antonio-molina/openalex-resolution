CREATE TEMP TABLE eq_routes AS
SELECT previous_ref,target,TRUE AS established,explanation,previous_ref AS subgroup
FROM eq_direct_draft WHERE accepted
