CREATE TEMP TABLE xhist_candidate_refs AS
WITH source AS (
 SELECT DISTINCT b.w,b.k,c.ref
 FROM xhist_block_map b JOIN xhist_corpus c USING(block)
)
SELECT w,k,COUNT(*) AS refs,IF(COUNT(*)<=192,ARRAY_AGG(ref ORDER BY ref LIMIT 192),[]) AS candidates
FROM source GROUP BY w,k
