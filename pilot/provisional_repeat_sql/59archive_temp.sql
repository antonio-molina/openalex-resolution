CREATE TEMP TABLE repeat_decision_archive AS
WITH changed AS (
 SELECT a.w,a.k,a.ts,a.previous_ref,a.profile_ref,a.profile_state,a.reason_code,
        COALESCE(e.peer,m.witness) AS peer,COALESCE(e.account,m.account) AS account,
        NULLIF(COALESCE(m.seed,i.seed),0) AS seed,COALESCE(e.topic,m.topic) AS topic,
        TO_BASE64(COALESCE(e.affiliation_key,m.affiliation_key)) AS affiliation,m.collaborator_1,m.collaborator_2,
        e.name_operation
 FROM draft_index a JOIN inventory i USING(w,k,ts) LEFT JOIN established_delta e USING(w,k,ts)
 LEFT JOIN merge_delta m USING(w,k,ts) WHERE a.previous_ref!=a.profile_ref
), packed AS (
 SELECT MOD(FARM_FINGERPRINT(CAST(w AS STRING)) & 9223372036854775807,131072) AS bucket,w,k,
        TO_JSON_STRING(STRUCT(w,k,UNIX_MICROS(ts) AS source_ts,previous_ref,profile_ref,profile_state,reason_code,
         peer.w AS peer_w,peer.k AS peer_k,UNIX_MICROS(peer.ts) AS peer_ts,account,seed,topic,affiliation,
         collaborator_1,collaborator_2,name_operation)) AS record
 FROM changed
)
SELECT bucket,COUNT(*) AS positions,COUNT(*) AS approved,CONCAT('[',STRING_AGG(record,',' ORDER BY w,k),']') AS payload
FROM packed GROUP BY bucket
