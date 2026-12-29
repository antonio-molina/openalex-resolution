SELECT reason,affiliation_state,COUNT(*) AS claims,COUNTIF(institution_id IS NOT NULL) AS proposals,
 SUM(ARRAY_LENGTH(raw_affiliation_offsets)) AS raw_offsets,SUM(ARRAY_LENGTH(linked_affiliation_offsets)) AS linked_offsets,
 COUNTIF(reason IS NULL OR author_offset<0 OR author_offset>=byline_size OR
  (institution_id IS NOT NULL)!=(affiliation_state='proposed')) AS errors
FROM `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.affiliation_decisions`
GROUP BY reason,affiliation_state ORDER BY reason
