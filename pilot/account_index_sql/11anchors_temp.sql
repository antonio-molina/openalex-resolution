CREATE TEMP TABLE account_pilot_anchors AS
WITH prior AS (
 SELECT w,k,ts,profile_ref,account,doi,published,case_id,stratum
 FROM `__RECENT__` WHERE stratum='missed_orcid'
 UNION ALL
 SELECT w,k,ts,profile_ref,account,doi,published,case_id,stratum FROM `__ANCHORED__`
), latest AS (
 SELECT e.w,e.k,e.ts,e.profile_ref,e.account,e.doi,r.publication_date AS published,
   FARM_FINGERPRINT(CONCAT('fresh-orcid-account-v1:',CAST(e.w AS STRING),':',CAST(e.k AS STRING))) AS ordering
 FROM `__ELIGIBLE__` e JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(e.w AS STRING)) AND r.updated_date=e.ts
 WHERE e.stratum='missed_orcid' AND r.publication_date<=DATE '2026-09-30'
 AND e.account NOT IN (SELECT account FROM prior) AND e.w NOT IN (SELECT w FROM prior)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY e.account ORDER BY r.publication_date DESC,ordering,e.w,e.k)=1
), fresh AS (
 SELECT * FROM latest QUALIFY ROW_NUMBER() OVER(PARTITION BY w ORDER BY ordering,k)=1
), fresh_limit AS (
 SELECT * FROM fresh ORDER BY published DESC,ordering,w,k LIMIT 24
)
SELECT * FROM prior UNION ALL
SELECT * EXCEPT(ordering),CONCAT('fresh_orcid:',CAST(w AS STRING),':',CAST(k AS STRING)),'fresh_orcid'
FROM fresh_limit
