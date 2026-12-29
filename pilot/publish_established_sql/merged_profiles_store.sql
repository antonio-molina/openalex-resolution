WITH members AS (
 SELECT m.survivor,p.*
 FROM `__DEST__.merge_membership` m JOIN `__BASE__.group_profiles` p ON p.profile_ref=m.member
), totals AS (
 SELECT survivor,SUM(works) AS works,SUM(authorships) AS authorships,MIN(first_year) AS first_year,
        MAX(last_year) AS last_year,MAX(NULLIF(orcid,'')) AS orcid,
        SUM(historical_authorships) AS historical_authorships,SUM(authorships_2025) AS authorships_2025,
        SUM(authorships_2026) AS authorships_2026
 FROM members GROUP BY survivor
), by_year AS (
 SELECT survivor,TO_JSON_STRING(ARRAY_AGG(STRUCT(year,works,authorships) ORDER BY year)) AS by_year_json
 FROM (
   SELECT survivor,CAST(JSON_VALUE(y,'$.year') AS INT64) AS year,
          SUM(CAST(JSON_VALUE(y,'$.works') AS INT64)) AS works,
          SUM(CAST(JSON_VALUE(y,'$.authorships') AS INT64)) AS authorships
   FROM members CROSS JOIN UNNEST(JSON_QUERY_ARRAY(by_year_json)) y GROUP BY survivor,year
 ) GROUP BY survivor
), aliases AS (
 SELECT survivor,TO_JSON_STRING(ARRAY_AGG(STRUCT(name,authorships,last_year)
                               ORDER BY authorships DESC,last_year DESC,name)) AS aliases_json
 FROM (
   SELECT survivor,JSON_VALUE(a,'$.name') AS name,
          SUM(CAST(JSON_VALUE(a,'$.authorships') AS INT64)) AS authorships,
          MAX(CAST(JSON_VALUE(a,'$.last_year') AS INT64)) AS last_year
   FROM members CROSS JOIN UNNEST(JSON_QUERY_ARRAY(aliases_json)) a GROUP BY survivor,name
 ) GROUP BY survivor
)
SELECT m.* EXCEPT(survivor) REPLACE(
 t.works AS works,t.authorships AS authorships,t.first_year AS first_year,t.last_year AS last_year,
 COALESCE(t.orcid,m.orcid) AS orcid,t.historical_authorships AS historical_authorships,
 t.authorships_2025 AS authorships_2025,t.authorships_2026 AS authorships_2026,
 COALESCE(y.by_year_json,'[]') AS by_year_json,COALESCE(a.aliases_json,'[]') AS aliases_json)
FROM members m JOIN totals t USING(survivor)
LEFT JOIN by_year y USING(survivor) LEFT JOIN aliases a USING(survivor)
WHERE m.profile_ref=m.survivor
