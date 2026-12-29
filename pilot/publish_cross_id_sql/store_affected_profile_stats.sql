WITH before_stats AS (
 SELECT previous_ref AS profile_ref,ANY_VALUE(previous_state) AS before_state,
 COUNT(*) AS before_count,COUNTIF(moved) AS moved_out
 FROM `__DEST__.affected_membership` GROUP BY previous_ref
), years AS (
 SELECT profile_ref,y,COUNT(*) AS n,COUNT(DISTINCT w) AS works
 FROM `__DEST__.affected_membership` GROUP BY profile_ref,y
), yearly AS (
 SELECT profile_ref,SUM(n) AS n,SUM(works) AS works,MIN(y) AS first_year,MAX(y) AS last_year,
 SUM(IF(y<=2024,n,0)) AS historical,SUM(IF(y=2025,n,0)) AS in_2025,SUM(IF(y=2026,n,0)) AS in_2026,
 TO_JSON_STRING(ARRAY_AGG(STRUCT(y AS year,works,n AS authorships) ORDER BY y)) AS by_year_json
 FROM years GROUP BY profile_ref
), alias_counts AS (
 SELECT profile_ref,raw_name,COUNT(*) AS n,MAX(y) AS last_year
 FROM `__DEST__.affected_membership` WHERE NULLIF(TRIM(raw_name),'') IS NOT NULL GROUP BY profile_ref,raw_name
), aliases AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(raw_name AS name,n AS authorships,last_year)
  ORDER BY n DESC,last_year DESC,raw_name)) AS aliases_json
 FROM alias_counts GROUP BY profile_ref
), details AS (
 SELECT profile_ref,COUNTIF(moved) AS moved_in,
 ARRAY_AGG(STRUCT(w,k,ts) ORDER BY y DESC,w,k LIMIT 1)[OFFSET(0)] AS anchor
 FROM `__DEST__.affected_membership` GROUP BY profile_ref
)
SELECT b.*,IFNULL(z.moved_in,0) AS moved_in,IFNULL(y.n,0) AS n,IFNULL(y.works,0) AS works,
 y.first_year,y.last_year,IFNULL(y.historical,0) AS historical,IFNULL(y.in_2025,0) AS in_2025,
 IFNULL(y.in_2026,0) AS in_2026,IFNULL(y.by_year_json,'[]') AS by_year_json,
 IFNULL(a.aliases_json,'[]') AS aliases_json,z.anchor
FROM before_stats b LEFT JOIN yearly y USING(profile_ref) LEFT JOIN aliases a USING(profile_ref)
LEFT JOIN details z USING(profile_ref)
