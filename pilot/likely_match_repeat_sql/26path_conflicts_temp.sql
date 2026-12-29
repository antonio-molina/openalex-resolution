CREATE TEMP TABLE lm_path_conflicts AS
WITH candidates AS (
 SELECT a.source,a.target,p.w,p.k
 FROM lm_path_edges a JOIN lm_positions p ON p.ref=a.source WHERE a.hops>1
), work_conflicts AS (
 SELECT DISTINCT a.source FROM candidates a JOIN lm_positions p ON p.ref=a.target AND p.w=a.w AND p.k!=a.k
), evidence_conflicts AS (
 SELECT a.source FROM lm_path_edges a JOIN lm_profiles s ON s.ref=a.source JOIN lm_profiles t ON t.ref=a.target
 LEFT JOIN lm_manual m ON m.a=LEAST(a.source,a.target) AND m.b=GREATEST(a.source,a.target)
 WHERE a.hops>1 AND (
  (s.account IS NOT NULL AND t.account IS NOT NULL AND s.account!=t.account)
  OR s.name_count>16 OR t.name_count>16 OR m.a IS NOT NULL
  OR (NOT (s.name_count=1 AND t.name_count=1 AND s.names[SAFE_OFFSET(0)]=t.names[SAFE_OFFSET(0)])
   AND likely_name_guard(TO_JSON_STRING(STRUCT(s.names AS a,t.names AS b)))='conflict'))
)
SELECT source FROM work_conflicts UNION DISTINCT SELECT source FROM evidence_conflicts
