CREATE TEMP TABLE lm_review_keys AS
WITH requested AS (
 SELECT DISTINCT target AS ref FROM lm_report_cases WHERE target IS NOT NULL
), recent AS (
 SELECT p.w,p.k,p.ts,p.ref
 FROM lm_positions p JOIN requested q USING(ref) JOIN lm_works h USING(w,ts)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY ref ORDER BY h.published DESC,h.year DESC,p.w DESC,p.k)<=7
)
SELECT w,k,ts,ref FROM recent
UNION DISTINCT
SELECT incoming.w,incoming.k,incoming.ts,source FROM lm_report_cases
UNION DISTINCT
SELECT supporting.w,supporting.k,supporting.ts,support_ref FROM lm_report_cases WHERE supporting IS NOT NULL
