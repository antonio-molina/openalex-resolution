CREATE TEMP TABLE scale_aliases AS
SELECT profile_ref,
 ARRAY_AGG(name ORDER BY authorships DESC,last_year DESC,name LIMIT 1)[OFFSET(0)] AS canonical_name,
 TO_JSON_STRING(ARRAY_AGG(STRUCT(name,authorships,last_year)
                         ORDER BY authorships DESC,last_year DESC,name)) AS aliases_json
FROM (
 SELECT profile_ref,TRIM(name) AS name,COUNT(*) AS authorships,MAX(y) AS last_year
 FROM scale_members WHERE NULLIF(TRIM(name),'') IS NOT NULL
 GROUP BY profile_ref,TRIM(name)
)
GROUP BY profile_ref
