WITH input AS (
 SELECT source AS previous_ref,target AS profile_ref,t.* EXCEPT(source,target)
 FROM `__TRANSPORT__` t
)
SELECT COUNT(*) AS routes,COUNT(DISTINCT r.previous_ref) AS unique_sources,
 COUNT(DISTINCT r.profile_ref) AS active_targets,
 COUNT(DISTINCT IF(r.target_state='grouped' AND NOT STARTS_WITH(r.previous_ref,'scitility-provisional:'),r.profile_ref,NULL)) AS established_merge_targets,
 COUNTIF(r.previous_ref=r.profile_ref OR t.previous_ref IS NOT NULL OR NOT r.retires_published_ref
   OR r.target_state NOT IN ('grouped','provisional') OR NULLIF(TRIM(r.explanation),'') IS NULL
   OR TO_JSON_STRING(r) IS DISTINCT FROM TO_JSON_STRING(i)) AS invalid
FROM `__DEST__.profile_route_delta` r
FULL OUTER JOIN input i ON r.previous_ref=i.previous_ref
LEFT JOIN `__DEST__.profile_route_delta` t ON r.profile_ref=t.previous_ref
