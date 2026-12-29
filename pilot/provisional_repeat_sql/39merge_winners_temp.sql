CREATE TEMP TABLE merge_winners AS
WITH dominated AS (
 SELECT DISTINCT CASE WHEN left_n<right_n THEN left_key ELSE right_key END AS membership_key
 FROM merge_overlaps WHERE disposition='overlap' AND overlap=LEAST(left_n,right_n) AND left_n!=right_n
), excluded AS (
 SELECT membership_key FROM dominated
 UNION DISTINCT SELECT left_key FROM merge_overlaps WHERE disposition='oversized'
), overlaps AS (
 SELECT left_key,right_key FROM merge_overlaps o LEFT JOIN excluded a ON o.left_key=a.membership_key
 LEFT JOIN excluded b ON o.right_key=b.membership_key
 WHERE o.disposition='overlap' AND a.membership_key IS NULL AND b.membership_key IS NULL
), competing AS (
 SELECT left_key AS membership_key FROM overlaps UNION DISTINCT SELECT right_key FROM overlaps
)
SELECT c.* FROM whole_candidates c LEFT JOIN excluded e USING(membership_key) LEFT JOIN competing m USING(membership_key)
WHERE c.incomplete_profiles=0 AND c.partial_profiles<=1 AND e.membership_key IS NULL AND m.membership_key IS NULL
