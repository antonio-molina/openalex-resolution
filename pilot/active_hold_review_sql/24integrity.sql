WITH draft AS (
 SELECT h.*,d.release_hold,d.decision,d.blockers
 FROM hold_bylines h LEFT JOIN hold_review_decisions d USING(profile_ref)
)
SELECT COUNT(*) AS positions,
 COUNT(DISTINCT CONCAT(w,':',k,':',ts)) AS unique_positions,
 COUNTIF(release_hold) AS released_positions,COUNTIF(NOT release_hold) AS retained_positions,
 COUNTIF(decision IS NULL) AS missing_decisions,
 COUNTIF(release_hold AND ARRAY_LENGTH(blockers)>0) AS released_blocked_positions,
 (SELECT COUNT(*) FROM draft a JOIN `__BASE__.multiple_orcid_holds` h
   ON h.work_id=CONCAT('https://openalex.org/W',a.w) AND h.source_updated_at=a.ts AND h.author_offset=a.k
   WHERE a.release_hold) AS explicit_case_positions_released,
 (SELECT COUNT(*) FROM hold_review_decisions d JOIN `__BASE__.case_profile_holds` h USING(profile_ref)
   WHERE d.release_hold) AS explicit_case_profiles_released
FROM draft
