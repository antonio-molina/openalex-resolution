CREATE TEMP TABLE po_checked AS
WITH history AS (
 SELECT ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT account) AS accounts,
 MAX(account) AS account,ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 17) AS names
 FROM po_positions GROUP BY ref
), pair_keys AS (
 SELECT DISTINCT source,target FROM po_ranked WHERE rule IN ('same_effective_orcid','openalex_id_with_context','cross_id_context')
), clashes AS (
 SELECT DISTINCT x.source,x.target
 FROM pair_keys x JOIN po_positions a ON a.ref=x.source JOIN po_positions b ON b.ref=x.target
  AND (a.w=b.w OR a.paper=b.paper)
), separations AS (
 SELECT DISTINCT LEAST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS a,
                 GREATEST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS b
 FROM `__MANUAL__` m LEFT JOIN `__ROUTES__` a ON m.a=a.source
 LEFT JOIN `__ROUTES__` b ON m.b=b.source
)
SELECT r.*, a.n AS source_size,b.n AS target_size,
 CASE WHEN r.rule IN ('insufficient_context','insufficient_name_alignment') THEN r.rule
  WHEN a.n IS NULL OR b.n IS NULL THEN 'incomplete_profile_history'
  WHEN a.accounts>1 OR b.accounts>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
       THEN 'conflicting_effective_orcids'
  WHEN a.n!=a.works OR b.n!=b.works OR c.source IS NOT NULL THEN 'same_paper_or_distinct_positions'
  WHEN s.a IS NOT NULL THEN 'verified_separation'
  WHEN ARRAY_LENGTH(a.names)>16 OR ARRAY_LENGTH(b.names)>16 THEN 'name_history_bound'
  WHEN likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))!='compatible'
       THEN 'incompatible_or_unconfirmed_history_names'
  ELSE 'eligible' END AS verdict
FROM po_ranked r LEFT JOIN history a ON a.ref=r.source LEFT JOIN history b ON b.ref=r.target
LEFT JOIN clashes c USING(source,target)
LEFT JOIN separations s ON s.a=LEAST(r.source,r.target) AND s.b=GREATEST(r.source,r.target)
