CREATE TEMP TABLE corrected_corpus AS
SELECT c.* REPLACE(COALESCE(r.survivor,c.profile_ref) AS profile_ref,
  IF(r.previous_ref IS NOT NULL OR h.profile_ref IS NOT NULL,'grouped',c.profile_state) AS profile_state)
FROM `__OLD_CORPUS__` c LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=c.profile_ref
LEFT JOIN `__BASE__.hold_release_overlay` h ON h.profile_ref=c.profile_ref AND c.profile_state='grouped_on_hold'
