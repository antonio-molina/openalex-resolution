CREATE TEMP TABLE xctx_name_positions AS
SELECT DISTINCT t.w AS target_w,t.k AS target_k,c.w,c.k,c.ref
FROM xctx_target_tokens t JOIN `__BLOCK_MAP__` b USING(w,k)
JOIN `__CORPUS__` c USING(block)
WHERE c.w!=t.w
