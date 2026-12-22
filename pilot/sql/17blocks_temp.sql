CREATE TEMP TABLE chosen_blocks AS
WITH summaries AS (
 SELECT block,COUNT(*) n,COUNT(DISTINCT seed) seeds,
 COUNT(DISTINCT compact) accounts,COUNTIF(seed IS NULL) missing,
 COUNT(*)>COUNT(DISTINCT id) repeated,
 LOGICAL_OR(IFNULL(flag OR kind='retraction',FALSE)) guarded
 FROM universe JOIN history USING(id,ts)
 WHERE block IS NOT NULL GROUP BY block
), strata AS (
 SELECT *, CASE
 WHEN n=1 THEN 'single'
 WHEN n BETWEEN 101 AND 160 THEN 'large'
 WHEN n BETWEEN 31 AND 100 THEN 'common'
 WHEN guarded THEN 'sensitive'
 WHEN repeated THEN 'within_work'
 WHEN missing>0 THEN 'missing_seed'
 WHEN REGEXP_CONTAINS(block,r'(consortium|committee|collaboration|study group)') THEN 'group'
 WHEN REGEXP_CONTAINS(block,r'[^\x00-\x7F]') THEN 'unicode'
 WHEN accounts>1 AND seeds=1 THEN 'mixed_seed'
 WHEN accounts=1 AND seeds>1 THEN 'fragmented'
 WHEN n<=5 THEN 'small'
 ELSE 'medium' END stratum
 FROM summaries WHERE n<=160
)
SELECT block,n,seeds,stratum FROM strata
QUALIFY ROW_NUMBER() OVER(PARTITION BY stratum ORDER BY FARM_FINGERPRINT(CONCAT('oa-2026-v1/',block)),block)
 <= CASE stratum WHEN 'single' THEN 5 WHEN 'large' THEN 2 WHEN 'common' THEN 4 WHEN 'small' THEN 24
 WHEN 'medium' THEN 20 WHEN 'unicode' THEN 15 WHEN 'fragmented' THEN 20 WHEN 'mixed_seed' THEN 10 ELSE 6 END
