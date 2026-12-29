SELECT (SELECT COUNT(*) FROM po_merge_cohorts) AS competing_sources,
 (SELECT COUNTIF(target_count>24) FROM po_merge_cohorts) AS oversized_sources,
 (SELECT SUM(incoming_positions) FROM po_merge_cohorts) AS competing_bylines,
 (SELECT SUM(DIV(target_count*(target_count-1),2)) FROM po_merge_cohorts) AS pair_instances,
 (SELECT COUNT(DISTINCT t) FROM po_merge_cohorts,UNNEST(targets) t) AS established_candidates
