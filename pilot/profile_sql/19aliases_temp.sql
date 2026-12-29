CREATE TEMP TABLE profile_aliases AS
WITH observed AS (
 SELECT ref,raw_name,COUNT(*) AS authorships,MAX(publication_year) AS last_year
 FROM group_evidence GROUP BY ref,raw_name
)
SELECT ref,ARRAY_AGG(STRUCT(raw_name AS name,authorships,last_year)
 ORDER BY authorships DESC,last_year DESC,raw_name) AS aliases
FROM observed GROUP BY ref
