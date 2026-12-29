CREATE TEMP TABLE prior_holds AS
WITH flagged AS (
 SELECT a.compact,TRUE AS reviewed_2025_flag,FALSE AS multiple_orcid_hold
 FROM anchors a JOIN `singular-ally-404614.openalex_resolution_sept26_2025_v1.anchor_review` f
 ON a.published_ref=f.published_ref
 UNION ALL
 SELECT p.compact,FALSE,TRUE
 FROM prior_accounts p JOIN `singular-ally-404614.openalex_resolution_sept26_2026_v1.multiple_orcid_holds` h
 ON p.id=h.work_id AND p.ts=h.source_updated_at AND p.k=h.author_offset
)
SELECT compact,LOGICAL_OR(reviewed_2025_flag) AS reviewed_2025_flag,
 LOGICAL_OR(multiple_orcid_hold) AS multiple_orcid_hold
FROM flagged GROUP BY compact
