SELECT COUNT(*) AS flags,COUNT(DISTINCT f.published_ref) AS distinct_flags,
 COUNTIF(a.provisional_identity_ref IS NULL OR a.authorship_count!=f.n_2026
   OR g.provisional_identity_ref IS NOT NULL OR f.accepted_2025!=0
   OR NOT (f.name_or_work_conflict OR f.cross_year_doi)) AS invalid
FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.anchor_review` f
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2026_v1.proposed_author_groups` a
 ON f.published_ref=a.provisional_identity_ref
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2025_v1.proposed_author_groups` g
 ON f.published_ref=g.provisional_identity_ref
