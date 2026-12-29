WITH candidates AS (
 SELECT a.work_id,a.source_updated_at,a.author_offset,a.profile_ref
 FROM `__BASE__.authorship_assignments` a JOIN `__DEST__.orcid_hold_releases` h
  ON h.profile_ref=a.profile_ref AND a.profile_state='grouped_on_hold' AND a.reason_code=h.previous_reason_code
), valid AS (
 SELECT h.profile_ref,h.held_bylines,COUNT(c.work_id) AS matched
 FROM `__DEST__.orcid_hold_releases` h LEFT JOIN candidates c USING(profile_ref)
 GROUP BY h.profile_ref,h.held_bylines
)
SELECT COUNT(*) AS profiles,SUM(matched) AS bylines,COUNTIF(matched!=held_bylines) AS mismatches,
 (SELECT COUNT(*) FROM `__DEST__.orcid_hold_releases` r JOIN `__BASE__.case_profile_holds` h USING(profile_ref)) AS explicit_case_profiles
FROM valid
