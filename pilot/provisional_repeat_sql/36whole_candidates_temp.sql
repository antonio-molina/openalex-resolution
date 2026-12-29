CREATE TEMP TABLE whole_candidates AS
WITH overlap_counts AS (
 SELECT c.membership_key,i.previous_ref AS ref,COUNT(*) AS hits
 FROM candidate_groups c CROSS JOIN UNNEST(c.members) m
 JOIN inventory i ON i.w=m.w AND i.k=m.k AND i.ts=m.ts
 GROUP BY c.membership_key,ref
), checked AS (
 SELECT a.membership_key,
        ARRAY_AGG(a.ref ORDER BY IFNULL(p.partial_attachment,FALSE) DESC,
             IFNULL(p.remaining_n,1) DESC,a.ref LIMIT 1)[OFFSET(0)] AS surviving_ref,
        COUNT(*) AS original_profiles,SUM(a.hits) AS members,
        COUNTIF(a.hits!=IFNULL(p.remaining_n,1)) AS incomplete_profiles,
        COUNTIF(p.partial_attachment) AS partial_profiles
 FROM overlap_counts a LEFT JOIN remaining_previous p ON p.previous_ref=a.ref
 GROUP BY a.membership_key
)
SELECT * FROM checked WHERE original_profiles>=2
