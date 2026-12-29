SELECT h.case_id,COUNT(*) endpoints,COUNTIF(a.work_id IS NOT NULL) matched,
 COUNT(DISTINCT a.provisional_identity_ref) distinct_proposals,
 COUNTIF(h.review_status!='hold_multiple_orcids') wrong_status
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.multiple_orcid_holds` h
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2026_v1.authorship_assignments` a
USING(work_id,source_updated_at,author_offset)
GROUP BY case_id ORDER BY case_id
