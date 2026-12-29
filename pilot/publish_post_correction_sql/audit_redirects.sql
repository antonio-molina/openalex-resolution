SELECT COUNT(*) AS redirects,COUNTIF(previous_ref=profile_ref) AS circular
FROM `__DEST__.profile_redirects`
