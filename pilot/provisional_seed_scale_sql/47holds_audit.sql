SELECT
 (SELECT COUNT(*) FROM scale_delta d
  JOIN `__BASE__.multiple_orcid_holds` h
   ON h.work_id=CONCAT('https://openalex.org/W',d.w)
   AND h.source_updated_at=d.ts AND h.author_offset=d.k) AS explicit_held_bylines_moved,
 (SELECT COUNT(*) FROM scale_routes r
  JOIN `__BASE__.case_profile_holds` h
   ON h.profile_ref=CONCAT('scitility-provisional:',TO_HEX(r.old_ref))) AS held_case_profiles_moved,
 (SELECT COUNT(*) FROM scale_routes r
  JOIN `__BASE__.profile_hold_events` h
   ON h.profile_ref=CONCAT('scitility-provisional:',TO_HEX(r.old_ref))) AS flagged_profiles_moved
