CREATE TEMP TABLE sampled_seeds AS
WITH ranked AS (
 SELECT *,COUNT(*) OVER(PARTITION BY size_band,has_account) AS population,
   ROW_NUMBER() OVER(PARTITION BY size_band,has_account ORDER BY
     FARM_FINGERPRINT(CONCAT('argo-provisional-seed-pilot-v1:',CAST(seed AS STRING))),seed) AS rank
 FROM seed_frame WHERE profiles>=2 AND n BETWEEN 2 AND 256
)
SELECT * FROM ranked
WHERE rank<=CASE size_band
 WHEN '002' THEN 14 WHEN '003_005' THEN 14 WHEN '006_012' THEN 10
 WHEN '013_032' THEN 7 WHEN '033_100' THEN 4 WHEN '101_256' THEN 2 END
