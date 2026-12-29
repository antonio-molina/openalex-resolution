SELECT profile_ref,canonical_name,orcid,profile_state,replay_review_state,authorships,works,first_year,last_year
FROM `__BASE__.group_profiles`
WHERE profile_ref IN (
 '18DEAFF495A0E06027B1F23C36225E15D5AA34B7B6B1D7694C03806F7AE8ECE1',
 'F0437438C57D7DD03DF00EAEBB1D037DFF39686270E7FB6BEF46BD37C6058961'
)
ORDER BY profile_ref
