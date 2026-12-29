CREATE TEMP TABLE ta_evaluated_full AS
WITH pair AS (
 SELECT DISTINCT source,target FROM ta_selected_full
), summary AS (
 SELECT profile_ref,COUNT(*) AS n,COUNT(DISTINCT paper) AS papers,COUNT(DISTINCT w) AS works,
 COUNT(DISTINCT account) AS account_count,MAX(account) AS account,LOGICAL_OR(held OR state='grouped_on_hold') AS held,
 ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 17) AS names,
 COUNT(DISTINCT block) AS name_count FROM ta_histories_full GROUP BY profile_ref
), overlap AS (
 SELECT DISTINCT x.source,x.target
 FROM pair x JOIN ta_histories_full p ON p.profile_ref=x.source
 JOIN ta_histories_full q ON q.profile_ref=x.target AND (p.w=q.w OR p.paper=q.paper)
), old_graph AS (
 SELECT DISTINCT LEAST(a,b) AS a,GREATEST(a,b) AS b FROM `__CONTROL__`
)
SELECT c.*,s.n AS source_n,t.n AS target_n,t.account AS history_target_account,t.names AS target_names,
 o.a IS NOT NULL AS prior_graph,
 CASE WHEN s.held OR t.held THEN 'active_identity_hold'
      WHEN m.a IS NOT NULL THEN 'explicit_separation'
      WHEN s.account_count>1 OR t.account_count>1 OR (s.account IS NOT NULL AND t.account IS NOT NULL AND s.account!=t.account)
        THEN 'conflicting_effective_orcid'
      WHEN p.source IS NOT NULL OR s.n!=s.papers OR t.n!=t.papers OR s.n!=s.works OR t.n!=t.works THEN 'same_paper_overlap'
      WHEN s.n!=1 THEN 'source_history_outside_singleton_pilot'
      WHEN t.name_count>16 THEN 'large_alias_history'
      ELSE 'eligible_for_evidence_check' END AS blocker
FROM ta_selected_full c JOIN summary s ON s.profile_ref=c.source JOIN summary t ON t.profile_ref=c.target
LEFT JOIN overlap p ON p.source=c.source AND p.target=c.target
LEFT JOIN `__SEPARATIONS__` m ON (m.a,m.b)=(LEAST(c.source,c.target),GREATEST(c.source,c.target))
LEFT JOIN old_graph o ON (o.a,o.b)=(LEAST(c.source,c.target),GREATEST(c.source,c.target))
