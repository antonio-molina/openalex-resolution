SELECT COUNT(*) AS active_profiles,COUNTIF(state='grouped') AS established_profiles,
 COUNTIF(state='provisional') AS provisional_profiles,SUM(n) AS bylines,
 SUM(IF(state='provisional',n,0)) AS provisional_bylines,
 COUNTIF(n=1) AS singleton_profiles,SUM(moved) AS bylines_moved,SUM(merged_nodes) AS merged_nodes,
 COUNTIF(n!=works) AS repeated_work_profiles,COUNTIF(accounts>1) AS multiple_account_profiles,
 COUNTIF(states>1) AS mixed_status_profiles
FROM lm_final_profiles
