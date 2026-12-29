CREATE TEMP TABLE os_merge_guards AS
SELECT p.*,a.n AS left_bylines,b.n AS right_bylines,a.account AS left_account,b.account AS right_account,
 CASE WHEN a.ref IS NULL OR b.ref IS NULL OR a.state!='grouped' OR b.state!='grouped' OR a.states!=1 OR b.states!=1
        THEN 'unavailable_established_profile'
  WHEN a.account_count>1 OR b.account_count>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
        THEN 'conflicting_effective_orcids'
  WHEN a.n!=a.works OR b.n!=b.works OR a.n!=a.papers OR b.n!=b.papers OR x.duplicate_positions>0
        THEN 'same_paper_or_distinct_positions'
  WHEN s.a IS NOT NULL THEN 'verified_separation'
  WHEN a.name_count>16 OR b.name_count>16 THEN 'name_history_bound'
  WHEN a.name_count=1 AND b.name_count=1 AND a.names[SAFE_OFFSET(0)]=b.names[SAFE_OFFSET(0)]
     AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(a.names[SAFE_OFFSET(0)],r'[\p{L}]{2,}'))>=2 THEN 'eligible'
  WHEN likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))!='compatible'
        THEN 'incompatible_or_unconfirmed_history_names'
  ELSE 'eligible' END AS guard
FROM os_pairs p LEFT JOIN os_profiles a ON a.ref=p.a LEFT JOIN os_profiles b ON b.ref=p.b
LEFT JOIN os_merge_overlap x ON x.a=p.a AND x.b=p.b
LEFT JOIN os_separations s ON s.a=p.a AND s.b=p.b
