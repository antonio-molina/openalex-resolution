CREATE TEMP TABLE corrected_clusters AS
WITH cliques AS (
 SELECT * FROM corrected_cliques_1 UNION ALL SELECT * FROM corrected_cliques_2 UNION ALL SELECT * FROM corrected_cliques_3
), ranked AS (
 SELECT q.group_key,q.priority,q.members,q.iteration,
 ARRAY_AGG(STRUCT(p.profile_ref,p.established,p.positions,p.canonical_name,p.catalog_account,p.accounts)
  ORDER BY p.established DESC,IFNULL(p.catalog_account IN UNNEST(p.accounts),FALSE) DESC,p.positions DESC,p.profile_ref
 ) AS ordered_profiles
 FROM cliques q CROSS JOIN UNNEST(q.members) ref JOIN corrected_profile_evidence p ON p.profile_ref=ref
 GROUP BY q.group_key,q.priority,q.members,q.iteration
), reserved AS (
 SELECT previous_ref AS ref FROM `__BASE__.profile_redirects`
), choice AS (
 SELECT *,ordered_profiles[OFFSET(0)] AS chosen,
  IF(ordered_profiles[OFFSET(0)].established,ordered_profiles[OFFSET(0)].profile_ref,
    UPPER(REGEXP_EXTRACT(ordered_profiles[OFFSET(0)].profile_ref,r'^scitility-provisional:([a-fA-F0-9]{64})$'))) AS survivor
 FROM ranked
)
SELECT c.* EXCEPT(ordered_profiles),NOT chosen.established AS promoted,
 c.survivor IS NULL OR (NOT chosen.established AND (g.profile_ref IS NOT NULL OR r.ref IS NOT NULL)) AS ref_collision
FROM choice c LEFT JOIN `__BASE__.group_profiles` g ON g.profile_ref=c.survivor
LEFT JOIN reserved r ON r.ref=c.survivor
