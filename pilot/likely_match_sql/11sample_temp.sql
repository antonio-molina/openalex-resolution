CREATE TEMP TABLE likely_sample AS
WITH frame AS (
 SELECT w,k,ts,ref,state,seed,account,block,held,
 COUNT(*) OVER(PARTITION BY ref) AS n,
 ROW_NUMBER() OVER(PARTITION BY ref ORDER BY FARM_FINGERPRINT(CONCAT('likely-pilot-v1:',w,':',k))) AS representative
 FROM `__POSITIONS__`
), labeled AS (
 SELECT *, CASE WHEN state='grouped_on_hold' THEN 'former_hold'
  WHEN account IS NOT NULL THEN 'provisional_orcid'
  WHEN n=1 AND IFNULL(seed,0)=0 THEN 'singleton_without_seed'
  WHEN n=1 THEN 'singleton_with_seed' ELSE 'multi_byline_provisional' END AS stratum
 FROM frame WHERE representative=1 AND state IN ('provisional','grouped_on_hold')
)
SELECT CONCAT('case-',w,'-',k) AS id,w,k,ts,ref,stratum,CAST(n AS INT64) AS size
FROM labeled
QUALIFY ROW_NUMBER() OVER(PARTITION BY stratum ORDER BY FARM_FINGERPRINT(CONCAT('likely-pilot-v1:',w,':',k)))
 <= CASE stratum WHEN 'singleton_with_seed' THEN 64 WHEN 'former_hold' THEN 48 ELSE 32 END
UNION ALL
SELECT c.id,p.w,p.k,p.ts,p.ref,'masked_control' AS stratum,1 AS size
FROM UNNEST(__CONTROLS__) c JOIN `__POSITIONS__` p USING(w,k,ts)
