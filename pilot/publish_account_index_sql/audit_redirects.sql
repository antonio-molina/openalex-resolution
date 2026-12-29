SELECT COUNT(*) AS redirects, COUNTIF(a.previous_ref=a.profile_ref OR r.source IS NOT NULL) AS invalid
FROM `__DEST__.profile_redirects` a LEFT JOIN `__DEST__.account_merge_routes` r ON r.source=a.profile_ref
