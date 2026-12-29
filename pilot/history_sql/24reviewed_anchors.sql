WITH flagged AS (
 SELECT COUNT(DISTINCT f.published_ref) flagged_refs,
 COUNTIF(a.origin_year IS DISTINCT FROM 2026 OR a.members_2026 IS DISTINCT FROM f.n_2026
  OR a.members_2025 IS DISTINCT FROM 0 OR f.accepted_2025!=0) flag_errors
 FROM `singular-ally-404614.openalex_resolution_sept26_2025_v1.anchor_review` f
 LEFT JOIN anchors a ON a.published_ref=f.published_ref
), held AS (
 SELECT COUNT(DISTINCT h.case_id) multiple_orcid_cases,
 COUNT(*) AS held_rows,
 COUNT(DISTINCT TO_JSON_STRING(STRUCT(h.case_id,h.work_id,h.source_updated_at,h.author_offset))) AS case_endpoints,
 COUNT(DISTINCT TO_JSON_STRING(STRUCT(h.work_id,h.source_updated_at,h.author_offset))) held_endpoints,
 COUNTIF(p.id IS NULL) missing_account
 FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.multiple_orcid_holds` h
 LEFT JOIN prior_accounts p ON p.id=h.work_id AND p.ts=h.source_updated_at AND p.k=h.author_offset
)
SELECT *, (SELECT COUNTIF(origin_year IS NULL) FROM anchors)
 + (SELECT COUNT(*) FROM (SELECT compact,block FROM anchors GROUP BY compact,block HAVING COUNT(*)>1))
 + flag_errors+missing_account errors FROM flagged CROSS JOIN held
