SELECT SUM(n) AS positions,SUM(IF(state='provisional',n,0)) AS provisional,
 SUM(IF(state='grouped',n,0)) AS established,SUM(IF(state='grouped_on_hold',n,0)) AS held,
 COUNT(*) AS profiles,COUNTIF(states!=1) AS inconsistent
FROM os_profiles
