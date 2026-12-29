CREATE TEMP TABLE bp_limited AS
SELECT *,COUNT(*) OVER(PARTITION BY w,k,ts) AS all_candidates,
 ROW_NUMBER() OVER(PARTITION BY w,k,ts ORDER BY IFNULL(account_papers,0)>0 DESC,
 IFNULL(coauthor_papers,0) DESC,IFNULL(aff_papers,0) DESC,target) AS candidate_rank
FROM bp_routes
QUALIFY candidate_rank<=12
