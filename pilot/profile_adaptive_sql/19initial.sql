SELECT COUNT(*) AS profiles,SUM(n) AS bylines,COUNTIF(state='provisional') AS provisional,
 SUM(IF(state='provisional',n,0)) AS provisional_bylines FROM ar_p00
