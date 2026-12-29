CREATE TEMP TABLE corrected_combined_edges AS
WITH remapped AS (
 SELECT e.*,COALESCE(a.survivor,e.ref_a) AS a,COALESCE(b.survivor,e.ref_b) AS b
 FROM `__OLD_EDGES__` e LEFT JOIN `__BASE__.profile_merge_routes` a ON a.previous_ref=e.ref_a
 LEFT JOIN `__BASE__.profile_merge_routes` b ON b.previous_ref=e.ref_b
), distinct_pairs AS (
 SELECT LEAST(a,b) AS ref_a,GREATEST(a,b) AS ref_b,priority,rule,account,proof_json,lw,lk,rw,rk
 FROM remapped WHERE a!=b
)
SELECT * FROM distinct_pairs QUALIFY ROW_NUMBER() OVER(PARTITION BY ref_a,ref_b
 ORDER BY priority DESC,rule,IFNULL(account,''),lw DESC,rw DESC,lk,rk)=1
