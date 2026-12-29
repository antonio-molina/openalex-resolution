CREATE TEMP TABLE indexed_review_members AS
WITH involved AS (
 SELECT source AS ref FROM indexed_review_cases
 UNION DISTINCT SELECT target FROM indexed_review_cases WHERE target IS NOT NULL
), proof AS (
 SELECT source AS ref,lw AS w,lk AS k,lts AS ts FROM indexed_review_cases WHERE lw IS NOT NULL
 UNION DISTINCT SELECT target,rw,rk,rts FROM indexed_review_cases WHERE rw IS NOT NULL
)
SELECT c.w,c.k,c.ts,c.ref,c.account,c.state,s.y,s.doi,
 ROW_NUMBER() OVER(PARTITION BY c.ref ORDER BY s.y DESC,t.published DESC,c.w DESC,c.k) AS recent_rank
FROM indexed_corpus c JOIN involved i USING(ref) JOIN `__SCOPE__` s USING(w,ts)
LEFT JOIN proof p USING(ref,w,k,ts)
LEFT JOIN indexed_titles t USING(w,ts)
QUALIFY recent_rank<=5 OR p.w IS NOT NULL
