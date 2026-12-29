CREATE TEMP TABLE ef_frame AS
WITH frame AS (
 SELECT d.w,d.k,d.ts,d.previous_ref AS source,d.profile_ref AS control_ref,d.profile_state AS control_state,
   d.account, d.block, d.paper, (d.previous_state='grouped_on_hold') AS held, h.year, d.final_explanation AS control_explanation,
   CASE WHEN h.year>=2025 THEN '2025–2026' WHEN h.year>=2022 THEN '2022–2024'
        WHEN h.year>=2018 THEN '2018–2021' ELSE '2014–2017' END AS period,
   IF(d.account IS NULL,'no_usable_orcid','usable_orcid') AS account_stratum
 FROM `__DRAFT__` d JOIN `__WORKS__` h USING(w,ts)
 LEFT JOIN `__OLD_FRAME__` old USING(w,k,ts)
 WHERE d.previous_state='provisional' AND old.w IS NULL
), numbered AS (
 SELECT *,COUNT(*) OVER(PARTITION BY period,account_stratum) AS population,
   ROW_NUMBER() OVER(PARTITION BY period,account_stratum ORDER BY
     FARM_FINGERPRINT(CONCAT('established-retrieval-validation-02:',w,':',k)),w,k) AS sample_rank
 FROM frame
)
SELECT * FROM numbered WHERE sample_rank<=IF(account_stratum='no_usable_orcid',800,100)
