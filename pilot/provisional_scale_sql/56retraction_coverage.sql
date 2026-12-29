WITH changed AS (
 SELECT w,k,ts,reason_code FROM established_delta
 UNION ALL SELECT w,k,ts,reason_code FROM provisional_delta
), source AS (
 SELECT i.reason_code,i.w,i.k,r.type='retraction' AS notice,IFNULL(r.is_retracted,FALSE) AS retracted
 FROM changed i JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',CAST(i.w AS STRING)) AND r.updated_date=i.ts
)
SELECT reason_code,COUNT(*) AS positions,COUNTIF(notice) AS notice_bylines,
       COUNTIF(retracted AND NOT IFNULL(notice,FALSE)) AS retracted_original_bylines
FROM source GROUP BY reason_code ORDER BY reason_code
