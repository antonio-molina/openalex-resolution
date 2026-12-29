CREATE TEMP TABLE rule_lookup AS
WITH account_keys AS (
 SELECT DISTINCT a.compact AS lookup_key
 FROM representative_sample s JOIN rule_positions p USING(w,k) JOIN rule_accounts a ON p.compact=a.compact
 WHERE s.lifecycle='unresolved'
), names AS (
 SELECT DISTINCT block FROM representative_sample WHERE lifecycle='unresolved' AND block IS NOT NULL
), seeds AS (
 SELECT DISTINCT seed FROM representative_sample WHERE lifecycle='unresolved' AND NOT has_orcid AND seed!=0
), keys AS (
 SELECT 'account' AS kind, account AS lookup_key,profile FROM rule_profiles JOIN account_keys ON account=lookup_key
 UNION ALL
 SELECT 'name',profile_name,profile FROM rule_profiles CROSS JOIN UNNEST(rule_profiles.names) AS profile_name
 JOIN names k ON profile_name=k.block
 UNION ALL
 SELECT 'seed',CAST(seed AS STRING),profile FROM rule_positions JOIN seeds USING(seed) WHERE profile IS NOT NULL
)
SELECT kind,lookup_key,COUNT(DISTINCT profile) AS total,ARRAY_AGG(DISTINCT profile ORDER BY profile LIMIT 25) AS refs
FROM keys GROUP BY kind,lookup_key
