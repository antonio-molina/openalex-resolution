CREATE TEMP TABLE lm_mapped AS
WITH possible AS (
 SELECT b.source,p,COALESCE(r.profile_ref,p.target) AS target
 FROM `__PREVIOUS_CHOICES__` b JOIN lm_focus f ON b.source=f.ref
 CROSS JOIN UNNEST(b.choices) p LEFT JOIN `__ACTIVE_ROUTES__` r ON r.previous_ref=p.target
)
SELECT s.source,
 s.p.* REPLACE(s.target AS target,b.n AS target_n,b.state AS target_state,a.n AS source_n,a.state AS source_state,
   a.account AS source_account,b.account AS target_account),
 CASE WHEN NOT a.unique_works OR NOT b.unique_works THEN 'separate_author_positions_on_same_work'
  WHEN a.account_count>1 OR b.account_count>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
       THEN 'conflicting_effective_orcids'
  WHEN a.name_count>16 OR b.name_count>16 THEN 'name_history_bound'
  WHEN m.a IS NOT NULL THEN 'verified_separation'
  WHEN a.name_count=1 AND b.name_count=1 AND a.names[SAFE_OFFSET(0)]=b.names[SAFE_OFFSET(0)] THEN 'eligible'
  WHEN likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))='conflict' THEN 'incompatible_full_names'
  ELSE 'eligible' END AS constraint_result
FROM possible s JOIN lm_profiles a ON a.ref=s.source JOIN lm_profiles b ON b.ref=s.target
LEFT JOIN lm_manual m ON m.a=LEAST(s.source,s.target) AND m.b=GREATEST(s.source,s.target)
WHERE s.source!=s.target
QUALIFY ROW_NUMBER() OVER(PARTITION BY s.source,s.target ORDER BY s.p.score DESC,s.p.target,s.p.witness.l.w,s.p.witness.r.w)=1
