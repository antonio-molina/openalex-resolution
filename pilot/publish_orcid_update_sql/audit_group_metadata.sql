WITH changed_refs AS (SELECT DISTINCT profile_ref FROM `__DEST__.assignment_delta`)
SELECT COUNT(*) AS changed_groups,
       COUNTIF(p.first_year IS NULL OR p.last_year IS NULL
               OR p.historical_authorships+p.authorships_2025+p.authorships_2026!=p.authorships
               OR (SELECT SUM(CAST(JSON_VALUE(y,'$.authorships') AS INT64))
                   FROM UNNEST(JSON_QUERY_ARRAY(p.by_year_json)) y) IS DISTINCT FROM p.authorships
               OR (SELECT SUM(CAST(JSON_VALUE(y,'$.works') AS INT64))
                   FROM UNNEST(JSON_QUERY_ARRAY(p.by_year_json)) y) IS DISTINCT FROM p.works
               OR (SELECT SUM(CAST(JSON_VALUE(a,'$.authorships') AS INT64))
                   FROM UNNEST(JSON_QUERY_ARRAY(p.aliases_json)) a) IS DISTINCT FROM p.authorships) AS invalid_metadata
FROM changed_refs JOIN `__DEST__.group_profiles` p USING(profile_ref)
