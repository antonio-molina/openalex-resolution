WITH counts AS (
 SELECT arm,COUNT(*) AS routes,COUNT(DISTINCT source) AS sources,
 COUNT(DISTINCT target) AS targets FROM ta_candidates GROUP BY arm
)
SELECT (SELECT COUNT(*) FROM ta_panel) AS panel_bylines,
 (SELECT COUNT(DISTINCT profile_ref) FROM ta_panel) AS panel_profiles,
 (SELECT COUNT(*) FROM ta_panel WHERE abbreviated) AS abbreviated,
 (SELECT COUNT(*) FROM ta_aliases) AS aligned_aliases,
 (SELECT COUNT(DISTINCT w) FROM ta_versions) AS alias_source_works,
 (SELECT COUNT(DISTINCT w) FROM (SELECT w FROM ta_versions GROUP BY w HAVING COUNT(*)>1)) AS multi_version_works,
 (SELECT COUNT(DISTINCT w) FROM ta_focal_team) AS team_focal_works,
 (SELECT COUNT(DISTINCT w) FROM ta_team_links) AS team_recurring_works,
 ARRAY(SELECT AS STRUCT * FROM counts ORDER BY arm) AS candidates
