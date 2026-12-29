CREATE TEMP TABLE compact_decision_archive AS
WITH cluster_rows AS (
  SELECT anchor.w AS w,anchor.k AS k,anchor.ts AS ts,reason_code,COUNT(*) AS n,
         ANY_VALUE(evidence_account) AS account,ANY_VALUE(evidence_seed) AS seed,
         ANY_VALUE(affiliation_key) AS affiliation,ANY_VALUE(topic) AS topic,
         ANY_VALUE(collaborator_1) AS collaborator_1,ANY_VALUE(collaborator_2) AS collaborator_2,
         CONCAT('[',STRING_AGG(TO_JSON_STRING([w,k,UNIX_MICROS(ts)]),',' ORDER BY w,k),']') AS members
  FROM provisional_delta GROUP BY anchor.w,anchor.k,anchor.ts,reason_code
), decision_rows AS (
 SELECT a.w,a.k,1 AS n,CONCAT('{"header":',TO_JSON_STRING(STRUCT(
                 d.profile_ref AS ref,a.reason_code AS reason,a.peer.w AS pw,a.peer.k AS pk,
                 UNIX_MICROS(a.peer.ts) AS pt,a.account AS account,NULLIF(i.seed,0) AS seed,
                 TO_BASE64(a.affiliation_key) AS aff,a.topic AS topic)),
             ',"members":',TO_JSON_STRING(STRUCT([a.w,a.k,UNIX_MICROS(a.ts)] AS temp)), '}') AS payload
 FROM established_delta a JOIN draft_index d USING(w,k,ts) JOIN inventory i USING(w,k,ts)
 UNION ALL
 SELECT w,k,n,CONCAT('{"header":',TO_JSON_STRING(STRUCT(
                 reason_code AS reason,w AS aw,k AS ak,UNIX_MICROS(ts) AS anchor_ts,account AS account,seed AS seed,
                 TO_BASE64(affiliation) AS aff,topic AS topic,collaborator_1 AS c1,collaborator_2 AS c2)),
             ',"members":',members,'}')
 FROM cluster_rows
 UNION ALL
 SELECT w,k,1,CONCAT('{"header":',TO_JSON_STRING(STRUCT(
                 profile_ref AS ref,'provisional_split_distinct_accounts' AS reason,previous_ref AS prior,
                 anchor.w AS aw,anchor.k AS ak,UNIX_MICROS(anchor.ts) AS anchor_ts,account AS account)),
             ',"members":',TO_JSON_STRING(STRUCT([w,k,UNIX_MICROS(ts)] AS temp)), '}')
 FROM split_delta
), packed AS (
 SELECT MOD(FARM_FINGERPRINT(CAST(w AS STRING)) & 9223372036854775807,131072) AS bucket,w,k,n,payload
 FROM decision_rows
)
SELECT bucket,SUM(n) AS positions,SUM(n) AS approved,
       CONCAT('[',STRING_AGG(payload,',' ORDER BY w,k),']') AS payload
FROM packed GROUP BY bucket
