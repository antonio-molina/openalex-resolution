SELECT f.origin_year,COUNT(*) AS flags,COUNT(DISTINCT f.published_ref) AS distinct_flags,
 COUNTIF(f.accepted_positions!=0 OR h.provisional_identity_ref IS NOT NULL
  OR f.members_2025!=IFNULL(a25.authorship_count,0) OR f.members_2026!=IFNULL(a26.authorship_count,0)
  OR f.reviewed_2025_flag!=(hold25.published_ref IS NOT NULL)
  OR CASE f.origin_year
   WHEN 2025 THEN a25.disposition IS DISTINCT FROM 'proposed_orcid_name' OR a26.provisional_identity_ref IS NOT NULL
   WHEN 2026 THEN a26.provisional_identity_ref IS NULL OR IFNULL(a25.disposition='proposed_orcid_name',FALSE)
   ELSE TRUE END) AS invalid
FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.anchor_review` f
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.proposed_author_groups` h
 ON f.published_ref=h.provisional_identity_ref
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2025_v1.proposed_author_groups` a25
 ON f.published_ref=a25.provisional_identity_ref
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2026_v1.proposed_author_groups` a26
 ON f.published_ref=a26.provisional_identity_ref
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_2025_v1.anchor_review` hold25 USING(published_ref)
GROUP BY f.origin_year ORDER BY f.origin_year
