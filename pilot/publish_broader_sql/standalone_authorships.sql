SELECT a.* FROM `__BASE__.standalone_authorships` a
WHERE a.profile_state='provisional'
 AND NOT EXISTS(SELECT 1 FROM `__DEST__.profile_route_delta` r WHERE r.previous_ref=a.profile_ref)
 AND NOT EXISTS(SELECT 1 FROM `__DEST__.affected_profile_stats` p WHERE p.profile_ref=a.profile_ref)
 AND NOT EXISTS(SELECT 1 FROM `__DEST__.assignment_delta` d WHERE d.work_id=a.work_id
  AND d.source_updated_at=a.source_updated_at AND d.author_offset=a.author_offset)
UNION ALL
SELECT a.* FROM `__DEST__.authorship_assignments` a
JOIN `__DEST__.affected_profile_stats` p ON p.profile_ref=a.profile_ref
WHERE a.profile_state='provisional' AND p.n=1
