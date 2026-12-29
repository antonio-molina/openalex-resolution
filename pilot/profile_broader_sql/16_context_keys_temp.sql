CREATE TEMP TABLE bp_panel_keys AS
SELECT p.w,p.k,p.ts,key.kind,key.token
FROM bp_panel p CROSS JOIN UNNEST(ARRAY_CONCAT(
 ARRAY(SELECT AS STRUCT 'affiliation' AS kind,x AS token FROM UNNEST(p.aff) x WHERE x IS NOT NULL),
 ARRAY(SELECT AS STRUCT 'coauthor' AS kind,x AS token FROM UNNEST(p.team) x WHERE x IS NOT NULL)
)) key
