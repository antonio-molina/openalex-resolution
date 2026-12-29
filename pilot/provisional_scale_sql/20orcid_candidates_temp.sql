CREATE TEMP TABLE orcid_candidates AS
WITH unique_profile AS (
 SELECT account,ANY_VALUE(profile_ref) AS profile_ref
 FROM profile_catalog WHERE account IS NOT NULL GROUP BY account
 HAVING COUNT(*)=1 AND LOGICAL_AND(active) AND MAX(name_count)<=64
), witness AS (
 SELECT p.account,p.profile_ref, i.block,
        ARRAY_AGG(STRUCT(i.w,i.k,i.ts) ORDER BY i.ts DESC,i.w,i.k LIMIT 1)[OFFSET(0)] AS peer
 FROM unique_profile p JOIN inventory i USING(profile_ref,account)
 WHERE i.full_name AND NOT i.repeated
 GROUP BY p.account,p.profile_ref,i.block
)
SELECT t.w,t.k,t.ts,p.profile_ref,p.peer,p.block AS peer_block,t.account,n.name_operation,
       'same_orcid_compatible_name' AS reason_code,CAST(NULL AS BYTES) AS affiliation_key,CAST(NULL AS STRING) AS topic
FROM inventory t JOIN safe_accounts a USING(account) JOIN witness p USING(account)
JOIN p2_compatible_names n ON t.block=n.target_name AND p.block=n.peer_name
WHERE t.profile_ref IS NULL AND t.full_name AND NOT t.repeated
QUALIFY ROW_NUMBER() OVER(PARTITION BY t.w,t.k ORDER BY n.name_operation,p.peer.ts DESC,p.peer.w,p.peer.k)=1
