SELECT COUNT(*) AS existing_redirects,
 COUNTIF(r.source IS NOT NULL) AS existing_references_following_a_new_route,
 COUNTIF(retired.source IS NOT NULL) AS retiring_refs_already_historical,
 COUNTIF(r.source IS NOT NULL AND old.previous_ref=r.target) AS potential_cycle
FROM `__BASE__.profile_redirects` old
LEFT JOIN indexed_routes r ON old.profile_ref=r.source
LEFT JOIN indexed_routes retired ON old.previous_ref=retired.source
