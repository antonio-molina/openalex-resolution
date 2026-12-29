CREATE TEMP TABLE os_merge_positions AS
WITH wanted AS (
 SELECT a AS ref FROM os_pairs UNION DISTINCT SELECT b FROM os_pairs
)
SELECT c.ref,c.w,c.k,c.ts,c.paper FROM os_core c JOIN wanted USING(ref)
