CREATE TEMP TABLE hold_name_decisions AS
SELECT profile_ref,forms,verdict.state AS name_state,verdict.operations,
 items[SAFE_OFFSET(CAST(verdict.a AS INT64))] AS left_witness,
 items[SAFE_OFFSET(CAST(verdict.b AS INT64))] AS right_witness
FROM hold_name_forms JOIN hold_name_verdicts USING(profile_ref)
