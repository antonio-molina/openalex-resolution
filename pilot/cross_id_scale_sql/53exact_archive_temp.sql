CREATE TEMP TABLE xid_exact_archive AS
WITH witness_rows AS (
 SELECT d.w,d.k,CONCAT('https://openalex.org/W',h.w) AS work_id,
   SAFE_CAST(JSON_VALUE(witness,'$.k') AS INT64) AS author_offset,
   FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',h.ts,'UTC') AS source_updated_at,
   JSON_VALUE(witness,'$.name_rule') AS name_rule,
   SAFE_CAST(JSON_VALUE(witness,'$.group') AS INT64) AS publication_family,
   JSON_VALUE_ARRAY(witness,'$.institutions') AS institution_signature_digests,
   JSON_VALUE_ARRAY(witness,'$.coauthors') AS coauthors
 FROM xid_draft d CROSS JOIN UNNEST(JSON_QUERY_ARRAY(d.proof)) witness
 JOIN xid_headers h ON h.w=SAFE_CAST(JSON_VALUE(witness,'$.w') AS INT64)
 WHERE NOT d.batch_collision
), exact_proof AS (
 SELECT w,k,ARRAY_AGG(STRUCT(work_id,author_offset,source_updated_at,name_rule,publication_family,
   institution_signature_digests,coauthors) ORDER BY publication_family,work_id,author_offset) AS witnesses
 FROM witness_rows GROUP BY w,k
)
SELECT TO_JSON_STRING(STRUCT(d.w,d.k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',d.ts,'UTC') AS source_updated_at,
 d.previous_ref,d.profile_ref,d.reason,d.points,d.runner_up,d.bound_used,d.publications,PARSE_JSON(d.components) AS components,
 proof.witnesses,d.explanation)) AS payload
FROM xid_draft d JOIN exact_proof proof USING(w,k) WHERE NOT d.batch_collision
