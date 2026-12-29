WITH selected AS (
 SELECT ref FROM corrected_clusters g CROSS JOIN UNNEST(g.members) ref WHERE NOT ref_collision
), checked AS (
 SELECT p.profile_ref,CASE WHEN ARRAY_LENGTH(p.names)<2 THEN 'single_form'
  ELSE corrected_name_check(
      ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(p.names) n),
      ARRAY(SELECT TO_JSON_STRING([n,n,NORMALIZE(n,NFD)]) FROM UNNEST(p.names) n),FALSE) END AS verdict
 FROM selected s JOIN corrected_profile_evidence p ON p.profile_ref=s.ref
)
SELECT COUNT(*) AS participating_profiles,COUNTIF(verdict='conflict') AS internal_name_conflicts
FROM checked
