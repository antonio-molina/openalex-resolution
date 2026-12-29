WITH years AS (
 SELECT profile_ref,y,COUNT(*) AS n FROM `__DEST__.merged_profile_history` GROUP BY profile_ref,y
), stats AS (
 SELECT profile_ref,SUM(n) AS n,MIN(y) AS first_year,MAX(y) AS last_year,
 SUM(IF(y<=2024,n,0)) AS historical,SUM(IF(y=2025,n,0)) AS in_2025,SUM(IF(y=2026,n,0)) AS in_2026,
 TO_JSON_STRING(ARRAY_AGG(STRUCT(y AS year,n AS works,n AS authorships) ORDER BY y)) AS by_year_json
 FROM years GROUP BY profile_ref
), aliases AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(raw_name AS name,n AS authorships,last_year)
   ORDER BY n DESC,last_year DESC,raw_name)) AS aliases_json
 FROM (SELECT profile_ref,raw_name,COUNT(*) AS n,MAX(y) AS last_year
  FROM `__DEST__.merged_profile_history` WHERE raw_name IS NOT NULL GROUP BY profile_ref,raw_name)
 GROUP BY profile_ref
)
SELECT s.*,COALESCE(a.aliases_json,'[]') AS aliases_json FROM stats s LEFT JOIN aliases a USING(profile_ref)
