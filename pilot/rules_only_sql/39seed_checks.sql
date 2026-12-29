SELECT y,
 COUNT(DISTINCT IF(seed_candidate,FORMAT('%d/%d',w,k),NULL)) AS cases_with_examined_seed_candidate,
 COUNT(DISTINCT IF(seed_candidate AND NOT blocked,FORMAT('%d/%d',w,k),NULL)) AS cases_with_unblocked_seed_candidate,
 COUNTIF(seed_candidate AND account IS NOT NULL) AS unexpected_usable_orcid_seed_hits
FROM rule_pairs GROUP BY y ORDER BY y DESC
