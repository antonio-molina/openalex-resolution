CREATE TEMP TABLE hold_flags AS
WITH flagged AS (
 SELECT published_ref AS ref,TRUE AS reviewed_2025,FALSE AS reviewed_historical,
 name_or_work_conflict,cross_year_doi,FALSE AS multiple_orcid_hold
 FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.anchor_review`
 UNION ALL
 SELECT published_ref,FALSE,TRUE,name_or_work_conflict,cross_year_doi,multiple_orcid_hold
 FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.anchor_review`
)
SELECT ref,LOGICAL_OR(reviewed_2025) AS reviewed_2025,LOGICAL_OR(reviewed_historical) AS reviewed_historical,
 LOGICAL_OR(name_or_work_conflict) AS name_or_work_conflict,LOGICAL_OR(cross_year_doi) AS cross_year_doi,
 LOGICAL_OR(multiple_orcid_hold) AS multiple_orcid_hold
FROM flagged GROUP BY ref
