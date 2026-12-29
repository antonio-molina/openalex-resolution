CREATE TEMP TABLE rule_needed AS
WITH evidence_keys AS (
 SELECT w,k FROM rule_context_pairs
 UNION DISTINCT
 SELECT a.w,a.k FROM rule_peers CROSS JOIN UNNEST(peer) a
)
SELECT k.w,k.k,s.ts FROM evidence_keys k JOIN work_scope s USING(w)
