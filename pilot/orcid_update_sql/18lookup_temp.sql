CREATE TEMP TABLE rule_lookup AS
WITH keys AS (
 SELECT 'account' AS kind,account AS lookup_key,profile FROM rule_profiles WHERE account IS NOT NULL
 UNION ALL
 SELECT 'name',name,profile FROM rule_profiles CROSS JOIN UNNEST(names) AS name

)
SELECT kind,lookup_key,COUNT(DISTINCT profile) AS total,ARRAY_AGG(DISTINCT profile ORDER BY profile LIMIT 25) AS refs
FROM keys GROUP BY kind,lookup_key
