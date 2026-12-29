WITH changed AS (
 SELECT profile_ref,COUNT(*) AS n FROM `__DEST__.assignment_delta` GROUP BY profile_ref
)
SELECT COUNT(*) AS profiles,
       COUNTIF(a.profile_ref IS NULL OR a.canonical_name IS DISTINCT FROM b.canonical_name
               OR a.orcid IS DISTINCT FROM b.orcid OR a.profile_state IS DISTINCT FROM b.profile_state
               OR a.authorships IS DISTINCT FROM b.authorships+d.n
               OR a.historical_authorships+a.authorships_2025+a.authorships_2026 IS DISTINCT FROM a.authorships
               OR a.authorships IS DISTINCT FROM (SELECT SUM(CAST(JSON_VALUE(y,'$.authorships') AS INT64))
                    FROM UNNEST(JSON_QUERY_ARRAY(a.by_year_json)) y)) AS invalid
FROM changed d JOIN `__BASE__.group_profiles` b USING(profile_ref)
LEFT JOIN `__DEST__.group_profiles` a USING(profile_ref)
