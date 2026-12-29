CREATE TEMP TABLE anchor_pilot_sample AS
WITH eligible AS (
 SELECT e.* FROM missed_pilot_eligible e
 WHERE e.stratum='missed_orcid'
 AND e.account NOT IN (SELECT account FROM missed_pilot_sample WHERE stratum='missed_orcid')
), anchored AS (
 SELECT DISTINCT c.account
 FROM `__CORPUS__` c LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=c.profile_ref
 WHERE c.account IN (SELECT account FROM eligible)
 AND (c.profile_state='grouped' OR r.previous_ref IS NOT NULL)
 AND c.full_name AND NOT c.explicit_hold AND NOT c.repeated
), dated AS (
 SELECT e.*,r.publication_date AS published,
   FARM_FINGERPRINT(CONCAT('anchor-pilot-v1:',CAST(e.w AS STRING),':',CAST(e.k AS STRING))) AS ordering
 FROM eligible e JOIN anchored a USING(account) JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(e.w AS STRING)) AND r.updated_date=e.ts
 WHERE r.publication_date<=DATE '2026-09-30'
 QUALIFY ROW_NUMBER() OVER(PARTITION BY e.account ORDER BY r.publication_date DESC, ordering,e.w,e.k)=1
), works AS (
 SELECT * FROM dated QUALIFY ROW_NUMBER() OVER(PARTITION BY w ORDER BY ordering,k)=1
)
SELECT * EXCEPT(ordering) REPLACE('missed_orcid_with_anchor' AS stratum),
 ROW_NUMBER() OVER(ORDER BY published DESC,ordering,w,k) AS sample_rank,
 CONCAT('missed_orcid_with_anchor:',CAST(w AS STRING),':',CAST(k AS STRING)) AS case_id
FROM works ORDER BY sample_rank LIMIT 24
