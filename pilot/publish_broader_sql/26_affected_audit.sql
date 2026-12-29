SELECT COUNT(*) AS positions,COUNT(DISTINCT profile_ref) AS profiles,COUNTIF(profile_state='grouped') AS established_bylines
FROM bp_affected_keys
