CREATE TEMP TABLE xhist_frame AS
WITH anchor_blocks AS (
 SELECT DISTINCT block FROM (
   SELECT block,ref FROM xhist_corpus WHERE state='grouped' AND block IS NOT NULL
   GROUP BY block,ref HAVING COUNT(*)>=2
 )
), random_panel AS (
 SELECT c.w,c.k,c.ts,'random_missing' AS cohort,s.y
 FROM xhist_corpus c JOIN `__SCOPE__` s USING(w,ts)
 WHERE c.state='provisional' AND c.account IS NULL AND NOT c.explicit_hold
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(CONCAT('xhist-random-1:',c.w,':',c.k)),c.w,c.k)<=420
), enriched AS (
 SELECT c.w,c.k,c.ts,'name_enriched_missing' AS cohort,s.y
 FROM xhist_corpus c JOIN anchor_blocks a USING(block)
 JOIN `__SCOPE__` s USING(w,ts)
 LEFT JOIN random_panel p ON p.w=c.w AND p.k=c.k
 WHERE c.state='provisional' AND c.account IS NULL AND NOT c.explicit_hold
   AND s.doi IS NOT NULL AND p.w IS NULL
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(CONCAT('xhist-enriched-1:',c.w,':',c.k)),c.w,c.k)<=540
), masked AS (
 SELECT c.w,c.k,c.ts,'masked_orcid_control' AS cohort,s.y
 FROM xhist_corpus c JOIN `__SCOPE__` s USING(w,ts)
 JOIN anchor_blocks a USING(block)
 WHERE c.state='grouped' AND c.account IS NOT NULL AND NOT c.explicit_hold AND s.doi IS NOT NULL
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(CONCAT('xhist-masked-1:',c.w,':',c.k)),c.w,c.k)<=120
), held AS (
 SELECT c.w,c.k,c.ts,'hold_control' AS cohort,s.y
 FROM xhist_corpus c JOIN `__SCOPE__` s USING(w,ts)
 WHERE c.state='grouped_on_hold'
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(CONCAT('xhist-hold-1:',c.w,':',c.k)),c.w,c.k)<=60
)
SELECT * FROM random_panel UNION ALL SELECT * FROM enriched
UNION ALL SELECT * FROM masked UNION ALL SELECT * FROM held
