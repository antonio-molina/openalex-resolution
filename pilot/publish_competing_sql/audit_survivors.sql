WITH mapped AS (
 SELECT previous_ref,profile_ref FROM `__DEST__.profile_redirects`
 UNION DISTINCT SELECT profile_ref,profile_ref FROM `__DEST__.profile_redirects`
), original AS (
 SELECT m.profile_ref,SUM(b.authorships) AS n
 FROM mapped m JOIN `__BASE__.group_profiles` b ON b.profile_ref=m.previous_ref GROUP BY m.profile_ref
), attached AS (
 SELECT profile_ref,COUNT(*) AS n FROM `__DEST__.assignment_delta`
 WHERE reason_code='attach_after_profile_merge' GROUP BY profile_ref
)
SELECT COUNT(*) AS survivors,
       COUNTIF(a.profile_ref IS NULL OR a.canonical_name IS DISTINCT FROM b.canonical_name
               OR a.orcid IS DISTINCT FROM b.orcid OR a.profile_state IS DISTINCT FROM b.profile_state
               OR a.authorships IS DISTINCT FROM o.n+IFNULL(d.n,0)
               OR a.historical_authorships+a.authorships_2025+a.authorships_2026 IS DISTINCT FROM a.authorships
               OR a.authorships IS DISTINCT FROM (
                   SELECT SUM(CAST(JSON_VALUE(y,'$.authorships') AS INT64))
                   FROM UNNEST(JSON_QUERY_ARRAY(a.by_year_json)) y)) AS bad_survivors
FROM original o JOIN `__BASE__.group_profiles` b USING(profile_ref)
LEFT JOIN `__DEST__.group_profiles` a USING(profile_ref) LEFT JOIN attached d USING(profile_ref)
