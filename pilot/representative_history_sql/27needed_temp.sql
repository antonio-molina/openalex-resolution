CREATE TEMP TABLE rule_needed AS
WITH positions AS (
 SELECT w,k FROM representative_sample
 UNION DISTINCT
 SELECT peer_work,peer_offset FROM sampled_histories
)
SELECT w,k,s.ts FROM positions JOIN work_scope s USING(w)
