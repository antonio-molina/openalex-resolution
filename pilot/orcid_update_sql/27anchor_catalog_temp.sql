CREATE TEMP TABLE update_anchor_catalog AS
SELECT p.account,COUNT(*) AS refs,
 ARRAY_AGG(STRUCT(p.profile AS ref,p.active,p.names,g.canonical_name AS display_name)
           ORDER BY p.profile LIMIT 1)[OFFSET(0)] AS anchor
FROM rule_profiles p
JOIN `singular-ally-404614.openalex_resolution_sept26_replay_2014_2026_v1.group_profiles` g
 ON p.profile=FROM_HEX(g.profile_ref)
WHERE p.account IS NOT NULL
GROUP BY p.account
