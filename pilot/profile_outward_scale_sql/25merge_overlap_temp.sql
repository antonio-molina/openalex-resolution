CREATE TEMP TABLE os_merge_overlap AS
SELECT p.a,p.b,COUNT(*) AS duplicate_positions
FROM os_pairs p JOIN os_merge_positions a ON a.ref=p.a
JOIN os_merge_positions b ON b.ref=p.b AND b.paper=a.paper
GROUP BY p.a,p.b
