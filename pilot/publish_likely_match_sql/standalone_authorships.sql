SELECT a.* FROM `__BASE__.standalone_authorships` a
WHERE a.profile_state='provisional' AND NOT EXISTS (SELECT 1 FROM `__DEST__.profile_route_delta` r WHERE a.profile_ref=r.previous_ref)
  AND NOT EXISTS (SELECT 1 FROM `__DEST__.profile_route_delta` r WHERE a.profile_ref=r.profile_ref)
