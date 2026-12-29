CREATE TEMP TABLE scale_annual AS
SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(year,works,authorships) ORDER BY year)) AS by_year_json
FROM (
 SELECT profile_ref,y AS year,COUNT(*) AS works,COUNT(*) AS authorships FROM scale_members GROUP BY profile_ref,year
)
GROUP BY profile_ref
