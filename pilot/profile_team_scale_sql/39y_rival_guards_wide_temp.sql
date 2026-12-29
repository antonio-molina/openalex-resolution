CREATE TEMP TABLE ct_rival_guards_wide AS
WITH unique_pairs AS (SELECT DISTINCT a,b FROM ct_rival_pairs_wide),
 overlap AS (
  SELECT DISTINCT x.a,x.b FROM unique_pairs x JOIN ct_histories a ON a.profile_ref=x.a
  JOIN ct_histories b ON b.profile_ref=x.b AND (a.w=b.w OR a.paper=b.paper)
)
SELECT x.a,x.b,
 CASE WHEN a.held OR b.held OR m.a IS NOT NULL THEN 'hold_or_explicit_separation'
      WHEN a.account_count>1 OR b.account_count>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
       THEN 'orcid_conflict'
      WHEN o.a IS NOT NULL THEN 'same_paper_overlap'
      WHEN likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))!='compatible' THEN 'name_guard'
      ELSE 'eligible' END AS status
FROM unique_pairs x JOIN ct_profiles a ON x.a=a.profile_ref JOIN ct_profiles b ON x.b=b.profile_ref
LEFT JOIN overlap o ON o.a=x.a AND o.b=x.b LEFT JOIN `__SEPARATIONS__` m ON m.a=x.a AND m.b=x.b
