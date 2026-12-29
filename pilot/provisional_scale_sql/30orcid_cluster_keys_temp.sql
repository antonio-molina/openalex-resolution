CREATE TEMP TABLE orcid_cluster_keys AS
WITH existing AS (SELECT DISTINCT account FROM profile_catalog WHERE account IS NOT NULL), available AS (
 SELECT i.w,i.k,i.ts,i.account,LOWER(TRIM(REGEXP_REPLACE(IFNULL(s.doi,''),r'^https?://(dx\.)?doi\.org/',''))) AS doi
 FROM inventory i JOIN safe_accounts a USING(account) JOIN current_works s USING(w)
 LEFT JOIN established_delta d USING(w,k) LEFT JOIN existing e ON e.account=i.account
 WHERE i.profile_ref IS NULL AND i.full_name AND NOT i.repeated AND d.w IS NULL AND e.account IS NULL
), account_groups AS (
 SELECT account,ARRAY_AGG(STRUCT(w,k,ts) ORDER BY w,k LIMIT 257) AS members FROM available
 GROUP BY account HAVING COUNT(*) BETWEEN 2 AND 256 AND COUNT(*)=COUNT(DISTINCT w)
    AND COUNTIF(doi!='')=COUNT(DISTINCT NULLIF(doi,''))
)
SELECT m.*, g.members[OFFSET(0)] AS anchor,'provisional_same_orcid_name' AS reason_code,
       g.account AS evidence_account,CAST(NULL AS INT64) AS evidence_seed,CAST(NULL AS BYTES) AS affiliation_key,
       CAST(NULL AS STRING) AS topic,CAST(NULL AS STRING) AS collaborator_1,CAST(NULL AS STRING) AS collaborator_2
FROM account_groups g CROSS JOIN UNNEST(g.members) m
