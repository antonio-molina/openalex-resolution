CREATE TEMP TABLE missed_pilot_sample AS
WITH dated AS (
 SELECT e.*,r.publication_date AS published,
   IF(e.stratum IN ('missed_orcid','masked_orcid'),e.account,e.block) AS selection_block,
   FARM_FINGERPRINT(CONCAT('newest-first-pilot-v1:',CAST(e.w AS STRING),':',CAST(e.k AS STRING))) AS ordering
 FROM missed_pilot_eligible e JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(e.w AS STRING)) AND r.updated_date=e.ts
 WHERE e.stratum IS NOT NULL AND r.publication_date<=DATE '2026-09-30'
 AND (e.stratum!='blank_orcid' OR NULLIF(TRIM(r.authorships.list[SAFE_OFFSET(e.k)].element.raw_orcid),'') IS NULL)
), works AS (
 SELECT * FROM dated QUALIFY ROW_NUMBER() OVER(PARTITION BY stratum,w ORDER BY ordering,k)=1
), blocks AS (
 SELECT * FROM works QUALIFY ROW_NUMBER() OVER(PARTITION BY stratum,selection_block ORDER BY published DESC,ordering,w,k)=1
), sample AS (
 SELECT *,ROW_NUMBER() OVER(PARTITION BY stratum ORDER BY published DESC,ordering,w,k) AS sample_rank FROM blocks
)
SELECT * EXCEPT(ordering,selection_block),CONCAT(stratum,':',CAST(w AS STRING),':',CAST(k AS STRING)) AS case_id
FROM sample WHERE sample_rank<=CASE stratum WHEN 'missed_orcid' THEN 64 WHEN 'blank_orcid' THEN 32 ELSE 20 END
