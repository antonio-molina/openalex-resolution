SELECT COUNTIF(r.hops>1) AS indirect_routes,
 COUNTIF(r.hops=1) AS direct_routes,
 COUNTIF(r.hops>5 OR r.hops!=ARRAY_LENGTH(r.path_refs)
      OR r.source NOT IN UNNEST(r.path_refs) OR r.target IN UNNEST(r.path_refs)) AS malformed,
 COUNTIF(f.ref IS NOT NULL) AS focal_profiles_retired,
 COUNTIF(f.state='provisional') AS provisional_profiles_retired,
 COUNTIF(f.competing) AS competing_profiles_retired,
 COUNTIF(f.ref IS NULL) AS nonfocal_profiles_retired
FROM lm_routes r LEFT JOIN lm_focus f ON f.ref=r.source
