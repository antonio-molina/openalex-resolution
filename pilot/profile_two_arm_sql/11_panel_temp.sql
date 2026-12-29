CREATE TEMP TABLE ta_panel AS
WITH focal AS (
 SELECT p.*, ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))<2 AS abbreviated
 FROM `__FINAL__` p JOIN `__WORKS__` h USING(w,ts)
 WHERE h.year=2026 AND p.state='provisional' AND p.account IS NULL AND NULLIF(TRIM(p.block),'') IS NOT NULL
)
SELECT * FROM focal
QUALIFY ROW_NUMBER() OVER(PARTITION BY abbreviated ORDER BY FARM_FINGERPRINT(CONCAT('two-arm:',profile_ref,':',w,':',k)),w,k)<=1500
