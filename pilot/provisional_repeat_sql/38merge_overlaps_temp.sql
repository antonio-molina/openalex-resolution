CREATE TEMP TABLE merge_overlaps AS
WITH bounded AS (
 SELECT *,COUNT(*) OVER(PARTITION BY w,k) AS options FROM merge_members
), big_blocks AS (
 SELECT DISTINCT membership_key FROM bounded WHERE options>64
), complete AS (
 SELECT b.* FROM bounded b LEFT JOIN big_blocks o USING(membership_key) WHERE o.membership_key IS NULL
), pairwise AS (
 SELECT a.membership_key AS left_key,b.membership_key AS right_key,ANY_VALUE(a.n) AS left_n,
        ANY_VALUE(b.n) AS right_n,COUNT(*) AS overlap
 FROM complete a JOIN complete b USING(w,k) WHERE a.membership_key<b.membership_key
 GROUP BY left_key,right_key
)
SELECT *,'overlap' AS disposition FROM pairwise
UNION ALL
SELECT membership_key,membership_key,0,0,0,'oversized' FROM big_blocks
