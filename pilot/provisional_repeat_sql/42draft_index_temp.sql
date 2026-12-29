CREATE TEMP TABLE draft_index AS
SELECT i.w,i.k,i.ts,i.previous_ref,COALESCE(e.profile_ref,m.profile_ref,i.previous_ref) AS profile_ref,
       IF(e.w IS NULL,i.profile_state,'grouped') AS profile_state,
       COALESCE(e.reason_code,IF(m.previous_ref!=m.profile_ref,m.reason_code,NULL),i.prior_reason) AS reason_code,
       i.profile_state='provisional' AS previously_provisional
FROM inventory i LEFT JOIN established_delta e USING(w,k,ts) LEFT JOIN merge_delta m USING(w,k,ts)
