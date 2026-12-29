CREATE TEMP TABLE broader_memberships AS
SELECT a.profile_ref,SAFE_CAST(REGEXP_EXTRACT(a.work_id,r'/W([0-9]+)$') AS INT64) AS w,
       a.source_updated_at AS ts,a.author_offset AS k,a.profile_state,a.reason_code
FROM broader_profiles p JOIN `__BASE__.authorship_assignments` a USING(profile_ref)
