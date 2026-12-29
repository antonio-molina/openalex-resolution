CREATE TEMP TABLE review_selection AS
WITH competition AS (
 SELECT w,k,ANY_VALUE(ts) AS ts FROM context_hits GROUP BY w,k HAVING COUNT(*)>1
), events AS (
 SELECT w,k,ts,'existing_attachment' AS outcome,reason_code,1 AS priority FROM established_delta
 UNION ALL SELECT w,k,ts,'provisional_group',m.reason_code,2 FROM merge_delta m WHERE m.previous_ref!=m.profile_ref
 UNION ALL
 SELECT d.w,d.k,d.ts,'provisional_split','retained_provisional_after_supported_split',3
 FROM draft_index d JOIN split_delta s USING(previous_ref) WHERE d.profile_ref=d.previous_ref
 QUALIFY ROW_NUMBER() OVER(PARTITION BY d.previous_ref ORDER BY d.w,d.k)=1
 UNION ALL SELECT r.w,r.k,i.ts,'rejected_duplicate',ARRAY_TO_STRING(r.guards,','),4
   FROM established_rejections r JOIN inventory i USING(w,k)
 UNION ALL SELECT w,k,ts,'competing_existing_profiles','competing_existing_profiles',5 FROM competition
 UNION ALL SELECT w,k,ts,'provisional_singleton','provisional_singleton',6 FROM draft_index
   WHERE reason_code='provisional_singleton' AND profile_ref=previous_ref
   AND MOD(FARM_FINGERPRINT(CONCAT(CAST(w AS STRING),'/',CAST(k AS STRING))),8192)=0
), unique_events AS (
 SELECT * FROM events QUALIFY ROW_NUMBER() OVER(PARTITION BY w,k ORDER BY priority)=1
), ranked AS (
 SELECT u.*,s.y,ROW_NUMBER() OVER(PARTITION BY u.outcome,u.reason_code,s.y ORDER BY
        FARM_FINGERPRINT(CONCAT('provisional-corpus-v2/',CAST(u.w AS STRING),'/',CAST(u.k AS STRING))),u.w,u.k) AS rank
 FROM unique_events u JOIN current_works s USING(w)
)
SELECT r.w,r.k,r.ts,r.y,r.outcome,r.reason_code,CONCAT(CAST(r.w AS STRING),':',CAST(r.k AS STRING)) AS case_id,
       d.profile_ref AS final_ref,d.previous_ref,COALESCE(a.profile_ref,m.previous_ref) AS considered_ref,
       COALESCE(a.peer,m.witness) AS peer,a.name_operation,COALESCE(a.account,m.account) AS account,
       COALESCE(a.topic,m.topic) AS topic
FROM ranked r JOIN draft_index d USING(w,k,ts)
LEFT JOIN established_candidates a USING(w,k,ts) LEFT JOIN merge_delta m USING(w,k,ts)
QUALIFY ROW_NUMBER() OVER(PARTITION BY (r.outcome='existing_attachment') ORDER BY r.rank,r.priority,r.y DESC,r.w,r.k)<=100
