SELECT COUNT(*) AS profiles,SUM(held_bylines) AS bylines,
 COUNTIF(reason_types!=1 OR canonical_name IS NULL OR catalog_bylines!=held_bylines) AS mismatches,
 COUNTIF(reason_code='hold_pending_indexed_doi_review') AS indexed_profiles,
 COUNTIF(reason_code='hold_pending_indexed_doi_review' AND indexed_records IS NULL) AS missing_index_links,
 COUNTIF(reason_code NOT IN ('hold_grouped_attribution','hold_pending_indexed_doi_review')) AS other_reasons,
 COUNTIF(account IS NULL) AS no_catalog_account
FROM hold_profiles
