SELECT COUNT(*) AS bylines,COUNTIF(r.previous_ref IS NOT NULL) AS moved,
 COUNTIF(r.established) AS newly_established,
 COUNTIF(r.previous_ref IS NOT NULL AND (p.held OR p.repeated OR p.state!='provisional')) AS protected_moves,
 COUNTIF(p.state='grouped_on_hold') AS active_holds,
 COUNTIF(p.held) AS all_protected,
 COUNTIF(p.state='provisional' AND NOT COALESCE(r.established,FALSE)) AS pending,
 COUNTIF(p.state='provisional' AND NOT COALESCE(r.established,FALSE) AND p.account IS NULL) AS pending_missing_orcid,
 COUNT(DISTINCT COALESCE(r.target,p.ref)) AS profiles,
 COUNT(DISTINCT IF(p.state!='provisional' OR COALESCE(r.established,FALSE),COALESCE(r.target,p.ref),NULL)) AS established_profiles
FROM `__POSITIONS__` p LEFT JOIN eq_routes r ON r.previous_ref=p.ref
