SELECT COUNT(*) group_count,SUM(authorship_count) occurrences,
 COUNTIF(authorship_count!=work_count OR authorship_count<2) invalid
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.proposed_author_groups`
