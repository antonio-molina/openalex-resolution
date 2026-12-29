CREATE TEMP TABLE eq_routes AS
SELECT previous_ref,target,target_state='grouped' AS established,explanation,previous_ref AS subgroup
FROM eq_account_draft
