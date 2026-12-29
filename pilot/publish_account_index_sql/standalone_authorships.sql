SELECT a.* FROM `__BASE__.standalone_authorships` a
LEFT JOIN `__DEST__.account_merge_routes` r ON r.source=a.profile_ref
LEFT JOIN `__DEST__.merged_profile_stats` s USING(profile_ref)
WHERE r.source IS NULL AND s.profile_ref IS NULL
