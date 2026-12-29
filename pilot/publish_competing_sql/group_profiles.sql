WITH mapped AS (
 SELECT previous_ref,profile_ref FROM `__DEST__.profile_redirects`
 UNION DISTINCT
 SELECT profile_ref,profile_ref FROM `__DEST__.profile_redirects`
), histories AS (
 SELECT m.profile_ref,b.works,b.authorships,b.first_year,b.last_year,b.historical_authorships,
        b.authorships_2025,b.authorships_2026,b.by_year_json,b.aliases_json
 FROM mapped m JOIN `__BASE__.group_profiles` b ON b.profile_ref=m.previous_ref
), incoming AS (
 SELECT profile_ref,publication_year,TRIM(raw_name) AS name
 FROM `__DEST__.assignment_delta` WHERE reason_code='attach_after_profile_merge'
), totals AS (
 SELECT profile_ref,SUM(works) AS works,SUM(authorships) AS authorships,MIN(first_year) AS first_year,
        MAX(last_year) AS last_year,SUM(historical_authorships) AS historical_authorships,
        SUM(authorships_2025) AS authorships_2025,SUM(authorships_2026) AS authorships_2026
 FROM (
   SELECT * EXCEPT(by_year_json,aliases_json) FROM histories
   UNION ALL
   SELECT profile_ref,1,1,publication_year,publication_year,
          IF(publication_year<=2024,1,0),IF(publication_year=2025,1,0),IF(publication_year=2026,1,0)
   FROM incoming
 ) GROUP BY profile_ref
), annual AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(year,works,authorships) ORDER BY year)) AS by_year_json
 FROM (
  SELECT profile_ref,year,SUM(works) AS works,SUM(authorships) AS authorships FROM (
    SELECT h.profile_ref,CAST(JSON_VALUE(y,'$.year') AS INT64) AS year,
           CAST(JSON_VALUE(y,'$.works') AS INT64) AS works,CAST(JSON_VALUE(y,'$.authorships') AS INT64) AS authorships
    FROM histories h CROSS JOIN UNNEST(JSON_QUERY_ARRAY(h.by_year_json)) y
    UNION ALL SELECT profile_ref,publication_year,1,1 FROM incoming
  ) GROUP BY profile_ref,year
 ) GROUP BY profile_ref
), aliases AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(name,authorships,last_year)
         ORDER BY authorships DESC,last_year DESC,name)) AS aliases_json
 FROM (
   SELECT profile_ref,name,SUM(authorships) AS authorships,MAX(last_year) AS last_year FROM (
      SELECT h.profile_ref,JSON_VALUE(a,'$.name') AS name,CAST(JSON_VALUE(a,'$.authorships') AS INT64) AS authorships,
             CAST(JSON_VALUE(a,'$.last_year') AS INT64) AS last_year
      FROM histories h CROSS JOIN UNNEST(JSON_QUERY_ARRAY(h.aliases_json)) a
      UNION ALL SELECT profile_ref,name,1,publication_year FROM incoming
   ) GROUP BY profile_ref,name
 ) GROUP BY profile_ref
)
SELECT b.* REPLACE(
     COALESCE(t.works,b.works) AS works,COALESCE(t.authorships,b.authorships) AS authorships,
     COALESCE(t.first_year,b.first_year) AS first_year,COALESCE(t.last_year,b.last_year) AS last_year,
     COALESCE(t.historical_authorships,b.historical_authorships) AS historical_authorships,
     COALESCE(t.authorships_2025,b.authorships_2025) AS authorships_2025,
     COALESCE(t.authorships_2026,b.authorships_2026) AS authorships_2026,
     COALESCE(y.by_year_json,b.by_year_json) AS by_year_json,COALESCE(a.aliases_json,b.aliases_json) AS aliases_json)
FROM `__BASE__.group_profiles` b
LEFT JOIN totals t USING(profile_ref) LEFT JOIN annual y USING(profile_ref) LEFT JOIN aliases a USING(profile_ref)
LEFT JOIN `__DEST__.profile_redirects` r ON r.previous_ref=b.profile_ref
WHERE r.previous_ref IS NULL
