WITH counts AS (
 SELECT profile_ref,COUNT(*) AS n,MIN(y) AS first_year,MAX(y) AS last_year,
        COUNTIF(y<=2024) AS historical,COUNTIF(y=2025) AS y2025,COUNTIF(y=2026) AS y2026
 FROM `__DEST__.assignment_delta` GROUP BY profile_ref
), annual AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(year,works,authorships) ORDER BY year)) AS by_year_json
 FROM (
   SELECT profile_ref,year,SUM(works) AS works,SUM(authorships) AS authorships
   FROM (
     SELECT d.profile_ref,d.y AS year,COUNT(*) AS works,COUNT(*) AS authorships
     FROM `__DEST__.assignment_delta` d GROUP BY d.profile_ref,d.y
     UNION ALL
     SELECT b.profile_ref,CAST(JSON_VALUE(y,'$.year') AS INT64),
            CAST(JSON_VALUE(y,'$.works') AS INT64),CAST(JSON_VALUE(y,'$.authorships') AS INT64)
     FROM `__BASE__.group_profiles` b JOIN counts c USING(profile_ref)
     CROSS JOIN UNNEST(JSON_QUERY_ARRAY(b.by_year_json)) y
   ) GROUP BY profile_ref,year
 ) GROUP BY profile_ref
), aliases AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(name,authorships,last_year)
                               ORDER BY authorships DESC,last_year DESC,name)) AS aliases_json
 FROM (
   SELECT profile_ref,name,SUM(authorships) AS authorships,MAX(last_year) AS last_year
   FROM (
     SELECT d.profile_ref,TRIM(d.raw_name) AS name,COUNT(*) AS authorships,MAX(d.y) AS last_year
     FROM `__DEST__.assignment_delta` d GROUP BY d.profile_ref,TRIM(d.raw_name)
     UNION ALL
     SELECT b.profile_ref,JSON_VALUE(a,'$.name'),CAST(JSON_VALUE(a,'$.authorships') AS INT64),
            CAST(JSON_VALUE(a,'$.last_year') AS INT64)
     FROM `__BASE__.group_profiles` b JOIN counts c USING(profile_ref)
     CROSS JOIN UNNEST(JSON_QUERY_ARRAY(b.aliases_json)) a
   ) GROUP BY profile_ref,name
 ) GROUP BY profile_ref
)
SELECT b.* REPLACE(
       b.works+COALESCE(c.n,0) AS works,b.authorships+COALESCE(c.n,0) AS authorships,
       IF(c.n IS NULL,b.first_year,LEAST(COALESCE(b.first_year,c.first_year),c.first_year)) AS first_year,
       IF(c.n IS NULL,b.last_year,GREATEST(COALESCE(b.last_year,c.last_year),c.last_year)) AS last_year,
       b.historical_authorships+COALESCE(c.historical,0) AS historical_authorships,
       b.authorships_2025+COALESCE(c.y2025,0) AS authorships_2025,
       b.authorships_2026+COALESCE(c.y2026,0) AS authorships_2026,
       COALESCE(y.by_year_json,b.by_year_json) AS by_year_json,
       COALESCE(a.aliases_json,b.aliases_json) AS aliases_json)
FROM `__BASE__.group_profiles` b LEFT JOIN counts c USING(profile_ref)
LEFT JOIN annual y USING(profile_ref) LEFT JOIN aliases a USING(profile_ref)
