CREATE TEMP TABLE ef_checked AS
WITH clashes AS (
 SELECT DISTINCT x.source,x.target
 FROM ef_links x JOIN ef_positions a ON a.ref=x.source
 JOIN ef_positions b ON b.ref=x.target AND (a.w=b.w OR a.paper=b.paper)
), separations AS (
 SELECT DISTINCT LEAST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS a,
                 GREATEST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS b
 FROM `__MANUAL__` m LEFT JOIN `__ROUTES__` a ON m.a=a.source
 LEFT JOIN `__ROUTES__` b ON m.b=b.source
)
SELECT r.*,i.control_ref AS draft_source,
 CASE WHEN r.rule IN ('insufficient_context','insufficient_name_alignment') THEN r.rule
  WHEN a.held OR b.held THEN 'held_profile'
  WHEN a.accounts>1 OR b.accounts>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
    THEN 'conflicting_effective_orcids'
  WHEN a.n!=a.works OR b.n!=b.works OR c.source IS NOT NULL THEN 'same_paper_or_distinct_positions'
  WHEN s.a IS NOT NULL THEN 'verified_separation'
  WHEN ARRAY_LENGTH(a.names)>16 OR ARRAY_LENGTH(b.names)>16 THEN 'name_history_bound'
  WHEN likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))!='compatible' THEN 'incompatible_or_unconfirmed_history_names'
  ELSE 'eligible' END AS verdict
FROM ef_ranked r JOIN ef_incoming i USING(w,k,ts)
JOIN ef_history a ON a.ref=i.control_ref JOIN ef_history b ON b.ref=r.target
LEFT JOIN clashes c ON c.source=i.control_ref AND c.target=r.target
LEFT JOIN separations s ON s.a=LEAST(i.control_ref,r.target) AND s.b=GREATEST(i.control_ref,r.target)
