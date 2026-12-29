CREATE TEMP TABLE consolidated_profiles AS
SELECT p.* REPLACE(IF(c.ref IS NULL,p.profile_state,'grouped_on_hold') AS profile_state)
FROM profile_review p LEFT JOIN (SELECT DISTINCT ref FROM case_memberships) c ON p.profile_ref=c.ref
