CREATE TEMP TABLE draft_index AS
WITH assignments AS (
 SELECT i.w,i.k,i.ts,
        COALESCE(s.profile_ref,d.profile_ref,i.profile_ref) AS assigned_ref,
        COALESCE(p.anchor,STRUCT(i.w,i.k,i.ts)) AS anchor,
        CASE WHEN s.w IS NOT NULL THEN 'provisional' WHEN d.w IS NOT NULL THEN 'grouped'
             WHEN i.profile_ref IS NOT NULL THEN i.profile_state ELSE 'provisional' END AS profile_state,
        COALESCE(IF(s.w IS NOT NULL,'provisional_split_distinct_accounts',NULL),d.reason_code,
                 IF(i.profile_ref IS NOT NULL,i.prior_reason,NULL),p.reason_code,'provisional_singleton') AS reason_code,
        i.profile_ref IS NULL AS previously_provisional
 FROM inventory i LEFT JOIN established_delta d USING(w,k,ts) LEFT JOIN provisional_delta p USING(w,k,ts)
 LEFT JOIN split_delta s USING(w,k,ts)
)
SELECT w,k,ts,COALESCE(assigned_ref,CONCAT('scitility-provisional:',LOWER(TO_HEX(SHA256(TO_JSON_STRING(STRUCT(
        anchor.k AS author_offset,'__RAW__' AS snapshot,
        FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',anchor.ts,'UTC') AS source_updated_at,
        CONCAT('https://openalex.org/W',CAST(anchor.w AS STRING)) AS work_id))))))) AS profile_ref,
       profile_state,reason_code,previously_provisional
FROM assignments
