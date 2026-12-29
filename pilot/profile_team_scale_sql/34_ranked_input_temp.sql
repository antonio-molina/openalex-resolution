CREATE TEMP TABLE ct_ranked_input AS
WITH screened AS (
 SELECT c.*,s.n AS source_n,t.n AS target_n,t.state AS target_state,s.account AS s_account,t.account AS t_account,
  CASE
   WHEN s.held OR t.held OR m.a IS NOT NULL THEN 'hold_or_explicit_separation'
   WHEN s.n!=1 THEN 'source_history_outside_singleton_rule'
   WHEN s.n!=s.papers OR t.n!=t.papers OR s.n!=s.works OR t.n!=t.works THEN 'same_paper_overlap_within_profile'
   WHEN t.name_count>16 THEN 'large_name_history'
   WHEN NOT EXISTS(SELECT 1 FROM UNNEST(t.names) n WHERE n=s.names[SAFE_OFFSET(0)]) THEN 'name_guard'
   WHEN EXISTS(SELECT 1 FROM UNNEST(t.names) n WHERE likely_name_guard(
     TO_JSON_STRING(STRUCT(s.names AS a,[n] AS b)))='conflict') THEN 'name_guard'
   WHEN s.account_count>1 OR t.account_count>1 OR (s.account IS NOT NULL AND t.account IS NOT NULL AND s.account!=t.account)
    THEN 'orcid_conflict'
   ELSE 'eligible'
  END AS status
 FROM ct_candidates c JOIN ct_profiles s ON s.profile_ref=c.source JOIN ct_profiles t ON t.profile_ref=c.target
 LEFT JOIN `__SEPARATIONS__` m ON (m.a,m.b)=(LEAST(c.source,c.target),GREATEST(c.source,c.target))
)
SELECT * FROM screened
