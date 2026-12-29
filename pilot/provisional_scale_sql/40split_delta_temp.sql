CREATE TEMP TABLE split_delta AS
SELECT i.w,i.k,i.ts,p.profile_ref AS previous_ref,p.account,p.anchor,
       CONCAT('scitility-provisional:',LOWER(TO_HEX(SHA256(TO_JSON_STRING(STRUCT(
        p.anchor.k AS author_offset,'__RAW__' AS snapshot,
        FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',p.anchor.ts,'UTC') AS source_updated_at,
        CONCAT('https://openalex.org/W',CAST(p.anchor.w AS STRING)) AS work_id)))))) AS profile_ref
FROM split_partitions p JOIN inventory i USING(profile_ref,account)
WHERE NOT p.retains_reference
