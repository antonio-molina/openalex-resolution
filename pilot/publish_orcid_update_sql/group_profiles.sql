WITH delta AS (
 SELECT profile_ref,ANY_VALUE(canonical_name) AS canonical_name,ANY_VALUE(orcid) AS orcid,
        COUNT(*) AS n,MIN(publication_year) AS first_year,MAX(publication_year) AS last_year,
        COUNTIF(publication_year<=2024) AS historical,COUNTIF(publication_year=2025) AS y2025,
        COUNTIF(publication_year=2026) AS y2026
 FROM `__DEST__.assignment_delta` GROUP BY profile_ref
), annual AS (
 SELECT profile_ref,publication_year AS year,COUNT(*) AS n
 FROM `__DEST__.assignment_delta` GROUP BY profile_ref,year
), aliases AS (
 SELECT profile_ref,raw_name AS name,COUNT(*) AS n,MAX(publication_year) AS last_year
 FROM `__DEST__.assignment_delta` GROUP BY profile_ref,name
), annual_rollup AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(year,works,authorships) ORDER BY year)) AS by_year_json
 FROM (
   SELECT profile_ref,year,SUM(works) AS works,SUM(authorships) AS authorships
   FROM (
     SELECT profile_ref,year,n AS works,n AS authorships FROM annual
     UNION ALL
     SELECT b.profile_ref,CAST(JSON_VALUE(y,'$.year') AS INT64),
            CAST(JSON_VALUE(y,'$.works') AS INT64),CAST(JSON_VALUE(y,'$.authorships') AS INT64)
     FROM `__BASE__.group_profiles` b JOIN delta USING(profile_ref),
          UNNEST(JSON_QUERY_ARRAY(b.by_year_json)) y
   ) GROUP BY profile_ref,year
 ) GROUP BY profile_ref
), alias_rollup AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(name,authorships,last_year)
                       ORDER BY authorships DESC,last_year DESC,name)) AS aliases_json
 FROM (
   SELECT profile_ref,name,SUM(authorships) AS authorships,MAX(last_year) AS last_year
   FROM (
     SELECT profile_ref,name,n AS authorships,last_year FROM aliases
     UNION ALL
     SELECT b.profile_ref,JSON_VALUE(a,'$.name'),CAST(JSON_VALUE(a,'$.authorships') AS INT64),
            CAST(JSON_VALUE(a,'$.last_year') AS INT64)
     FROM `__BASE__.group_profiles` b JOIN delta USING(profile_ref),
          UNNEST(JSON_QUERY_ARRAY(b.aliases_json)) a
   ) GROUP BY profile_ref,name
 ) GROUP BY profile_ref
)
SELECT COALESCE(b.profile_ref,d.profile_ref) AS profile_ref,
       COALESCE(b.canonical_name,d.canonical_name) AS canonical_name,
       COALESCE(b.orcid,CONCAT(SUBSTR(d.orcid,1,4),'-',SUBSTR(d.orcid,5,4),'-',
                              SUBSTR(d.orcid,9,4),'-',SUBSTR(d.orcid,13,4))) AS orcid,
       COALESCE(b.profile_state,'grouped') AS profile_state,
       COALESCE(b.origin_slice_end,GREATEST(2024,d.first_year)) AS origin_slice_end,
       COALESCE(b.works,0)+COALESCE(d.n,0) AS works,
       COALESCE(b.authorships,0)+COALESCE(d.n,0) AS authorships,
       IF(d.n IS NULL,b.first_year,LEAST(COALESCE(b.first_year,d.first_year),d.first_year)) AS first_year,
       IF(d.n IS NULL,b.last_year,GREATEST(COALESCE(b.last_year,d.last_year),d.last_year)) AS last_year,
       COALESCE(b.historical_authorships,0)+COALESCE(d.historical,0) AS historical_authorships,
       COALESCE(b.authorships_2025,0)+COALESCE(d.y2025,0) AS authorships_2025,
       COALESCE(b.authorships_2026,0)+COALESCE(d.y2026,0) AS authorships_2026,
       COALESCE(y.by_year_json,b.by_year_json) AS by_year_json,
       COALESCE(a.aliases_json,b.aliases_json) AS aliases_json,
       COALESCE(b.replay_review_state,'no_additional_hold') AS replay_review_state
FROM `__BASE__.group_profiles` b FULL JOIN delta d ON b.profile_ref=d.profile_ref
LEFT JOIN annual_rollup y ON y.profile_ref=d.profile_ref
LEFT JOIN alias_rollup a ON a.profile_ref=d.profile_ref
