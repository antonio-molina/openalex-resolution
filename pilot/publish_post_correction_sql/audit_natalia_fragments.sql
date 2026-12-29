WITH routes AS (
 SELECT survivor,ARRAY_AGG(STRUCT(previous_ref,prior_bylines,rule,proof_json) ORDER BY previous_ref) AS retired
 FROM `__DEST__.profile_merge_routes`
 WHERE survivor='18DEAFF495A0E06027B1F23C36225E15D5AA34B7B6B1D7694C03806F7AE8ECE1' GROUP BY survivor
), history AS (
 SELECT profile_ref,ARRAY_AGG(STRUCT(w,k,y,raw_name) ORDER BY w,k) AS works
 FROM `__DEST__.merged_profile_history`
 WHERE profile_ref='18DEAFF495A0E06027B1F23C36225E15D5AA34B7B6B1D7694C03806F7AE8ECE1' GROUP BY profile_ref
)
SELECT d.bylines AS reviewed_bylines,d.input_profiles,r.retired,h.works
FROM `__DEST__.profile_merge_totals` d JOIN routes r ON r.survivor=d.profile_ref JOIN history h ON h.profile_ref=d.profile_ref
WHERE d.profile_ref='18DEAFF495A0E06027B1F23C36225E15D5AA34B7B6B1D7694C03806F7AE8ECE1'
