SELECT COUNT(*) AS positions,COUNTIF(invalid!=0) AS invalid,
 COUNTIF(profile_ref=previous_ref) AS no_change,COUNTIF(profile_state='provisional') AS provisional
FROM bp_assignment_delta
