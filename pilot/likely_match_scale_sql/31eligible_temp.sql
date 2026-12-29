CREATE TEMP TABLE lm_eligible AS
WITH structural AS (
 SELECT e.*,a.n AS source_n,a.state AS source_state,a.account AS source_account,b.account AS target_account,
  CASE WHEN NOT a.unique_works OR NOT b.unique_works THEN 'repeated_work_in_profile'
       WHEN a.account_count>1 OR b.account_count>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
          THEN 'conflicting_effective_orcids'
       WHEN a.name_count>16 OR b.name_count>16 THEN 'name_history_bound'
       WHEN m.a IS NOT NULL THEN 'verified_separation'
       ELSE 'eligible' END AS constraint_result,
  CASE WHEN a.name_count=1 AND b.name_count=1 AND a.names[SAFE_OFFSET(0)]=b.names[SAFE_OFFSET(0)]
      AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(a.names[SAFE_OFFSET(0)],r'[\p{L}]{2,}'))>=2
      THEN 'compatible'
      WHEN a.name_count>16 OR b.name_count>16 OR a.names IS NULL OR b.names IS NULL THEN 'unknown'
      ELSE likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b))) END AS names_result
 FROM lm_evidence e JOIN lm_profiles a ON e.source=a.ref JOIN lm_profiles b ON e.target=b.ref
 LEFT JOIN lm_manual m ON LEAST(e.source,e.target)=LEAST(m.a,m.b) AND GREATEST(e.source,e.target)=GREATEST(m.a,m.b)
)
SELECT * FROM structural
