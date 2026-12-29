CREATE TEMP TABLE sub_buckets AS
WITH unique_postings AS (
 SELECT DISTINCT p.block,p.seed,k.kind,k.signal,p.ref,s.n
 FROM sub_positions p JOIN sub_profiles s USING(ref)
 CROSS JOIN UNNEST(ARRAY_CONCAT(
  ARRAY(SELECT AS STRUCT 'affiliation' AS kind, v AS signal FROM UNNEST(p.institutions) v),
  ARRAY(SELECT AS STRUCT 'coauthor' AS kind, v AS signal FROM UNNEST(p.coauthors) v WHERE v!=p.block))) k
 WHERE p.state='provisional' AND s.safe AND p.seed>0
)
SELECT block,seed,kind,signal,COUNT(*) AS size,
 ARRAY_AGG(STRUCT(ref,n) ORDER BY n DESC,ref LIMIT 64) AS choices
FROM unique_postings GROUP BY block,seed,kind,signal
HAVING COUNT(*) BETWEEN 2 AND 64 AND SUM(n)<=256
