CREATE TEMP TABLE os_checked AS
SELECT r.* REPLACE(COALESCE(m.witnesses,[]) AS witnesses),a.account AS source_account,b.account AS target_account,b.n AS target_n,q.block AS focal_block,
 CASE WHEN r.target IS NULL THEN 'bounded_posting'
  WHEN r.rule='insufficient_context' THEN r.rule
  WHEN m.target IS NULL OR (r.rule='same_effective_orcid' AND NOT m.account_hit)
    OR (r.rule='openalex_id_with_context' AND NOT m.seed_hit)
    OR (r.rule='cross_id_context' AND NOT
      ((m.context_papers>=2 AND (m.team_hit OR (m.aff_papers>=2 AND m.nearby_aff))) OR m.corroborated_single))
        THEN 'insufficient_exact_byline_witnesses'
  WHEN a.ref IS NULL OR b.ref IS NULL OR a.state!='provisional' OR b.state!='grouped'
      OR a.states!=1 OR b.states!=1 THEN 'unavailable_profile'
  WHEN a.account_count>1 OR b.account_count>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
       THEN 'conflicting_effective_orcids'
  WHEN b.n!=b.works OR b.n!=b.papers THEN 'repeated_paper_in_target_history'
  WHEN s.a IS NOT NULL THEN 'verified_separation'
  WHEN r.rule='same_effective_orcid' THEN 'eligible'
  WHEN b.name_count>16 THEN 'name_history_bound'
  WHEN b.name_count=1 AND q.block=b.names[SAFE_OFFSET(0)]
      AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(q.block,r'[\p{L}]{2,}'))>=2 THEN 'eligible'
  WHEN likely_name_guard(TO_JSON_STRING(STRUCT([q.block] AS a,b.names AS b)))!='compatible'
      THEN 'incompatible_or_unconfirmed_history_names'
  ELSE 'eligible' END AS constraint_result
FROM os_routes r LEFT JOIN os_exact_matches m USING(w,k,ts,source,target)
LEFT JOIN os_candidate_names q ON q.w=r.w AND q.k=r.k AND q.ts=r.ts AND q.ref=r.source
LEFT JOIN os_profiles a ON a.ref=r.source LEFT JOIN os_profiles b ON b.ref=r.target
LEFT JOIN os_separations s ON s.a=LEAST(r.source,r.target) AND s.b=GREATEST(r.source,r.target)
