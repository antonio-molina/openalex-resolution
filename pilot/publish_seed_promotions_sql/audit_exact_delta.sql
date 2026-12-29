WITH mapped AS (
 SELECT d.w,d.k,d.ts,d.previous_ref,d.profile_ref,COUNT(a.work_id) AS n,
        COUNTIF(a.profile_state='provisional' AND a.profile_ref=CONCAT('scitility-provisional:',TO_HEX(d.previous_ref))) AS matching
 FROM `__DEST__.assignment_delta` d
 LEFT JOIN `__BASE__.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',d.w) AND a.source_updated_at=d.ts AND a.author_offset=d.k
 GROUP BY d.w,d.k,d.ts,d.previous_ref,d.profile_ref
)
SELECT COUNT(*) AS positions,COUNTIF(n!=1 OR matching!=1) AS baseline_errors,
 (SELECT COUNT(*) FROM `__DEST__.assignment_delta` d
  LEFT JOIN `__DEST__.promotion_routes` r ON r.old_ref=d.previous_ref AND r.seed=d.seed AND r.profile_ref=d.profile_ref
  WHERE r.old_ref IS NULL OR NULLIF(r.op,'') IS NULL OR (r.aff='' AND r.team='')) AS proof_errors,
 (SELECT COUNT(*) FROM `__DEST__.assignment_delta` d
  JOIN `__BASE__.multiple_orcid_holds` h
   ON h.work_id=CONCAT('https://openalex.org/W',d.w)
   AND h.source_updated_at=d.ts AND h.author_offset=d.k) AS explicit_held_bylines_moved,
 (SELECT COUNT(*) FROM `__DEST__.promotion_routes` r JOIN `__BASE__.case_profile_holds` h
   ON h.profile_ref=CONCAT('scitility-provisional:',TO_HEX(r.old_ref))) AS held_case_profiles_moved,
 (SELECT COUNT(*) FROM `__DEST__.promotion_routes` r JOIN `__BASE__.profile_hold_events` h
   ON h.profile_ref=CONCAT('scitility-provisional:',TO_HEX(r.old_ref))) AS flagged_profiles_moved
FROM mapped
