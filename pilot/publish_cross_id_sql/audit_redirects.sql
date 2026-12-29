SELECT COUNT(*) AS redirects,COUNTIF(r.previous_ref=r.profile_ref OR r.profile_ref IS NULL) AS invalid,
 COUNTIF(d.n=0) AS redirect_targets_with_disposition
FROM `__DEST__.profile_redirects` r LEFT JOIN `__DEST__.affected_profile_stats` d ON d.profile_ref=r.profile_ref
