WITH moved AS (
 SELECT previous_ref AS profile_ref,COUNT(*) AS moved_out
 FROM `__DEST__.assignment_delta` GROUP BY previous_ref
), updated AS (
 SELECT p.profile_ref,p.authorships AS previous_authorships,
 IF(r.previous_ref IS NOT NULL,0,COALESCE(s.n,p.authorships)) AS remaining_authorships,
 COALESCE(m.moved_out,0) AS moved_out,
 CASE WHEN r.previous_ref IS NOT NULL THEN 'retired_with_profile_redirect'
  WHEN m.profile_ref IS NOT NULL THEN 'partially_reassigned'
  ELSE 'retained_with_additions' END AS disposition
 FROM `__BASE__.provisional_profiles` p LEFT JOIN moved m USING(profile_ref)
 LEFT JOIN `__DEST__.affected_profile_stats` s USING(profile_ref)
 LEFT JOIN `__DEST__.profile_route_delta` r ON r.previous_ref=p.profile_ref
 WHERE m.profile_ref IS NOT NULL OR s.profile_ref IS NOT NULL OR r.previous_ref IS NOT NULL
)
SELECT b.* FROM `__BASE__.profile_dispositions` b WHERE NOT EXISTS(
 SELECT 1 FROM updated u WHERE u.profile_ref=b.profile_ref)
UNION ALL SELECT * FROM updated
