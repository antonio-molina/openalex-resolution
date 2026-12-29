SELECT COUNT(*) AS prior_redirects,COUNTIF(n.previous_ref IS NOT NULL) AS retargeted_prior_redirects
FROM `__BASE__.profile_redirects` p LEFT JOIN new_redirects n ON p.profile_ref=n.previous_ref
