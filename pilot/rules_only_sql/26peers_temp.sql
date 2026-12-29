CREATE TEMP TABLE rule_peers AS
WITH needed AS (SELECT DISTINCT profile FROM rule_context_pairs)
SELECT profile,ARRAY_AGG(STRUCT(w,k,block) ORDER BY y DESC,w DESC,k LIMIT 5) AS peer
FROM rule_profile_works JOIN needed USING(profile)
GROUP BY profile
