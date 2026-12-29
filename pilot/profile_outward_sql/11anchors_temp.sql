CREATE TEMP TABLE po_anchors AS
WITH frame AS (
 SELECT a.ref,a.n,a.account,a.names,a.example,
   IF(a.account IS NULL,'without_usable_orcid','with_usable_orcid') AS account_stratum,
   CASE WHEN a.n<5 THEN '2–4' WHEN a.n<10 THEN '5–9' WHEN a.n<25 THEN '10–24'
        WHEN a.n<75 THEN '25–74' ELSE '75–250' END AS size_stratum
 FROM `__CATALOG__` a JOIN `__FINAL_CATALOG__` v ON a.ref=v.profile_ref
 WHERE a.state='grouped' AND v.state='grouped' AND a.n BETWEEN 2 AND 250
   AND a.unique_works AND a.account_count<=1 AND a.name_count BETWEEN 1 AND 16
), numbered AS (
 SELECT *,COUNT(*) OVER(PARTITION BY size_stratum,account_stratum) AS cohort_population,
 ROW_NUMBER() OVER(PARTITION BY size_stratum,account_stratum ORDER BY
   FARM_FINGERPRINT(CONCAT('profile-outward-pilot-01:',ref)),ref) AS rank
 FROM frame
)
SELECT * FROM numbered WHERE rank<=10
