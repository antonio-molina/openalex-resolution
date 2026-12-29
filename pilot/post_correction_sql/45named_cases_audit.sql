SELECT p.profile_ref,p.canonical_name,p.catalog_account,p.accounts,p.positions,p.manually_separate,
 d.survivor,d.survivor_before,d.rule,d.proof_json,COALESCE(g.profile_ref,d.survivor) AS resulting_profile
FROM corrected_profile_evidence p
LEFT JOIN corrected_routes d ON d.previous_ref=p.profile_ref
LEFT JOIN corrected_profile_delta g ON g.preserved_or_origin_ref=p.profile_ref
WHERE p.profile_ref IN (
 '18DEAFF495A0E06027B1F23C36225E15D5AA34B7B6B1D7694C03806F7AE8ECE1',
 'F0437438C57D7DD03DF00EAEBB1D037DFF39686270E7FB6BEF46BD37C6058961',
 '5DEACBF1A4F7A73F51BBF5A53A08F90EE9EF7B08DE37B95641B013FD47B0F48C') ORDER BY profile_ref
