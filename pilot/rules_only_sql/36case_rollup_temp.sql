CREATE TEMP TABLE rule_year_cases AS
SELECT g.y,g.state,COUNT(*) AS positions,COUNTIF(g.lacks_usable_orcid) AS without_usable_orcid,
 COUNTIF(g.seed_total>0 AND g.lacks_usable_orcid) AS seed_retrieval_cases,
 COUNTIF(r.fingerprint IS NOT NULL) AS ai_cases,
 COUNTIF(r.fingerprint IS NOT NULL AND g.state='compatible_name_shadow') AS ai_cases_variant_shadow,
 COUNTIF(r.heuristic_candidates>0) AS heuristic_cases,
 COUNTIF(r.candidate_total>12) AS ai_shortlist_truncated
FROM rule_case_gate g LEFT JOIN rule_requests r USING(w,k,y)
GROUP BY g.y,g.state
