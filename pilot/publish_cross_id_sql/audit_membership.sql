WITH exact AS (
 SELECT d.*, m.previous_ref AS member_source,m.profile_ref AS member_target,m.previous_state,m.account,m.explicit_hold,
  s.before_state AS target_state
 FROM `__DEST__.attachment_delta` d LEFT JOIN `__DEST__.affected_membership` m
  ON d.w=m.w AND d.k=m.k AND d.ts=m.ts AND m.moved
 LEFT JOIN `__DEST__.affected_profile_stats` s ON s.profile_ref=d.profile_ref
)
SELECT COUNT(*) AS positions,
 COUNTIF(member_source IS DISTINCT FROM previous_ref OR member_target IS DISTINCT FROM profile_ref
   OR previous_state IS DISTINCT FROM 'provisional' OR target_state IS DISTINCT FROM 'grouped'
   OR account IS NOT NULL OR explicit_hold) AS invalid,
 (SELECT COUNT(*) FROM `__DEST__.affected_profile_stats` WHERE n!=before_count+moved_in-moved_out) AS invalid_profiles,
 (SELECT COUNT(*) FROM `__DEST__.affected_profile_stats` WHERE n=0 AND before_state='provisional') AS depleted,
 (SELECT COUNT(*) FROM `__DEST__.affected_membership` WHERE moved) AS moved
FROM exact
