SELECT COUNT(*) AS routes,COUNT(DISTINCT r.previous_ref) AS unique_sources,
 COUNT(DISTINCT r.profile_ref) AS active_targets,
 COUNT(DISTINCT IF(NOT STARTS_WITH(r.previous_ref,'scitility-provisional:'),r.profile_ref,NULL)) AS established_merge_targets,
 COUNTIF(r.previous_ref=r.profile_ref OR t.previous_ref IS NOT NULL OR d.decision_id IS NULL
   OR d.round_number<r.retired_round OR NULLIF(TRIM(d.explanation),'') IS NULL) AS invalid
FROM `__DEST__.profile_route_delta` r
LEFT JOIN `__DEST__.profile_route_delta` t ON r.profile_ref=t.previous_ref
LEFT JOIN `__DEST__.route_decisions` d ON r.decision_id=d.decision_id
