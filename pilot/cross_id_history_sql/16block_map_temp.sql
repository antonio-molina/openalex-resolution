CREATE TEMP TABLE xhist_block_map AS
WITH pairs AS (
 SELECT DISTINCT t.w,t.k,p,q FROM xhist_target_tokens t,UNNEST(t.tokens) p,UNNEST(t.tokens) q
 WHERE p<q AND t.cohort!='hold_control'
), hits AS (
 SELECT DISTINCT p.w,p.k,b.block
 FROM xhist_wanted_blocks b,UNNEST(b.tokens) a,UNNEST(b.tokens) z
 JOIN pairs p ON p.p=a AND p.q=z WHERE a<z
)
SELECT h.w,h.k,h.block FROM hits h
