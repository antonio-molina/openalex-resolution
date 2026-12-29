WITH annual AS (
  SELECT a.profile_ref,scope_row.y AS year,COUNT(*) AS n,
         ARRAY_AGG(STRUCT(a.w,a.k,a.ts) ORDER BY a.w,a.k LIMIT 1)[OFFSET(0)] AS earliest_key
  FROM `__INDEX__` a JOIN `__SCOPE__` scope_row USING(w,ts)
  WHERE a.profile_state='provisional'
  GROUP BY a.profile_ref,year
)
SELECT profile_ref,SUM(n) AS works,MIN(year) AS first_year,MAX(year) AS last_year,
       ARRAY_AGG(earliest_key ORDER BY earliest_key.w,earliest_key.k LIMIT 1)[OFFSET(0)] AS anchor,
       TO_JSON_STRING(ARRAY_AGG(STRUCT(year,n AS works,n AS authorships) ORDER BY year)) AS by_year_json
FROM annual GROUP BY profile_ref
