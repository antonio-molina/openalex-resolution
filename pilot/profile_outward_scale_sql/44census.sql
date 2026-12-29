SELECT COUNT(*) AS active_profiles,SUM(n) AS bylines,COUNTIF(state='grouped') AS established_profiles,
 COUNTIF(state='provisional') AS provisional_profiles,SUM(IF(state='provisional',n,0)) AS provisional_bylines,
 SUM(IF(state='grouped',n,0)) AS established_bylines,SUM(IF(state='grouped_on_hold',n,0)) AS active_holds,
 COUNTIF(n=1) AS singleton_profiles,SUM(changed) AS moves,COUNTIF(account_count>1) AS multiple_orcid_profiles,
 COUNTIF(n!=works) AS same_work_profiles,COUNTIF(changed>0 AND n!=papers) AS changed_profiles_with_paper_overlap,
 COUNTIF(states!=1) AS inconsistent_profiles
FROM os_final_profiles
