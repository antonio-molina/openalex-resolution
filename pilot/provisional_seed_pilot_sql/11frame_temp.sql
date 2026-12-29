CREATE TEMP TABLE seed_frame AS
SELECT seed,COUNT(*) AS n,COUNT(DISTINCT previous_ref) AS profiles,COUNTIF(account IS NOT NULL)>0 AS has_account,
 CASE
   WHEN COUNT(*)=1 THEN 'single'
   WHEN COUNT(*)=2 THEN '002'
   WHEN COUNT(*)<=5 THEN '003_005'
   WHEN COUNT(*)<=12 THEN '006_012'
   WHEN COUNT(*)<=32 THEN '013_032'
   WHEN COUNT(*)<=100 THEN '033_100'
   WHEN COUNT(*)<=256 THEN '101_256'
   ELSE '257_plus'
 END AS size_band
FROM `__INVENTORY__`
WHERE profile_state='provisional' AND IFNULL(seed,0)>0
GROUP BY seed
