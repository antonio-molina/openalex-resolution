CREATE TEMP TABLE corrected_profile_delta AS
WITH members AS (
 SELECT g.survivor, SUM(p.positions) AS bylines,ARRAY_CONCAT_AGG(p.accounts) AS accounts
 FROM corrected_clusters g CROSS JOIN UNNEST(g.members) ref JOIN corrected_profile_evidence p ON p.profile_ref=ref
 WHERE NOT g.ref_collision GROUP BY g.survivor
)
SELECT g.survivor AS profile_ref,g.chosen.profile_ref AS preserved_or_origin_ref,
 g.chosen.canonical_name AS canonical_name,g.promoted,g.iteration,g.priority,
 ARRAY_LENGTH(g.members) AS input_profiles,
 m.bylines, ARRAY(SELECT DISTINCT o FROM UNNEST(m.accounts) o ORDER BY o) AS effective_orcids
FROM corrected_clusters g JOIN members m USING(survivor) WHERE NOT ref_collision
