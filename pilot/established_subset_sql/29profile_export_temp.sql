CREATE TEMP TABLE broader_profile_export AS
WITH holds AS (
 SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__BASE__.multiple_orcid_holds`
), held_profiles AS (
 SELECT profile_ref FROM `__BASE__.case_profile_holds`
 UNION DISTINCT SELECT profile_ref FROM `__BASE__.profile_hold_events`
)
SELECT p.profile_ref,TO_JSON_STRING(STRUCT(
 ANY_VALUE(p.orcid) AS orcid,ANY_VALUE(p.canonical_name) AS canonical_name,
 ANY_VALUE(p.works) AS works,ANY_VALUE(p.first_year) AS first_year,ANY_VALUE(p.last_year) AS last_year,
 ANY_VALUE(g.origin_slice_end) AS origin_slice_end,ANY_VALUE(p.aliases_json) AS aliases_json,
 ARRAY_AGG(STRUCT(m.w,m.k,m.profile_state,
   IF(h.work_id IS NOT NULL OR hp.profile_ref IS NOT NULL,'hold_explicit_source',m.reason_code) AS reason_code)
   ORDER BY m.w,m.k) AS members
)) AS payload
FROM broader_profiles p JOIN broader_memberships m USING(profile_ref)
JOIN `__BASE__.group_profiles` g ON g.profile_ref=p.profile_ref
LEFT JOIN held_profiles hp ON hp.profile_ref=p.profile_ref
LEFT JOIN holds h ON h.work_id=CONCAT('https://openalex.org/W',CAST(m.w AS STRING))
                 AND h.source_updated_at=m.ts AND h.author_offset=m.k
GROUP BY p.profile_ref
