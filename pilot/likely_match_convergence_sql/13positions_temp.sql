CREATE TEMP TABLE lm_positions AS
SELECT w,k,ts,profile_ref AS ref,profile_state AS state,profile_ref AS previous_ref,profile_state AS previous_state,
 account,block,held,paper
FROM `__PREVIOUS_POSITIONS__`
