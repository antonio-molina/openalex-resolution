WITH counts AS (
 SELECT profile_ref,COUNT(*) AS n FROM broader_memberships GROUP BY profile_ref
), profile_parity AS (
 SELECT COUNTIF(c.n IS NULL OR c.n!=p.authorships) AS profile_count_errors
 FROM broader_profiles p LEFT JOIN counts c USING(profile_ref)
), target_parity AS (
 SELECT COUNT(*) AS joined_targets,COUNTIF(a.profile_state!='unresolved' OR a.profile_ref!=c.original_ref) AS target_errors
 FROM broader_contests c JOIN `__BASE__.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(c.w AS STRING)) AND a.source_updated_at=c.ts AND a.author_offset=c.k
), protected_targets AS (
 SELECT COUNT(*) AS explicit_hold_targets
 FROM broader_contests c JOIN `__BASE__.multiple_orcid_holds` h
 ON h.work_id=CONCAT('https://openalex.org/W',CAST(c.w AS STRING)) AND h.source_updated_at=c.ts AND h.author_offset=c.k
)
SELECT * FROM profile_parity CROSS JOIN target_parity CROSS JOIN protected_targets
