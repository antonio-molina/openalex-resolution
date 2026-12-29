CREATE TEMP TABLE os_review_keys AS
WITH targets AS (
 SELECT DISTINCT target AS ref FROM os_review_cases WHERE target IS NOT NULL
), recent AS (
 SELECT p.w,p.k,p.ts,t.ref
 FROM os_core p LEFT JOIN os_merges a ON a.source=p.ref
 JOIN targets t ON t.ref=COALESCE(a.target,p.ref) JOIN `__WORKS__` h USING(w,ts)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY t.ref ORDER BY h.published DESC,h.year DESC,p.w DESC,p.k)<=5
)
SELECT w,k,ts,ref FROM recent
UNION DISTINCT SELECT incoming.w,incoming.k,incoming.ts,source FROM os_review_cases WHERE incoming.w IS NOT NULL
UNION DISTINCT SELECT supporting.w,supporting.k,supporting.ts,support_ref FROM os_review_cases WHERE supporting.w IS NOT NULL
