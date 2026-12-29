WITH a AS (
 SELECT COUNT(*) AS attachments, COUNTIF(explanation IS NULL OR ARRAY_LENGTH(witnesses)=0) AS invalid_attachments,
 COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k,source_updated_at_us))) AS exact_positions
 FROM os_attachment_transport
), m AS (
 SELECT COUNT(*) AS established_merges,COUNTIF(explanation IS NULL OR ARRAY_LENGTH(witnesses)=0) AS invalid_merges
 FROM os_merge_transport
), r AS (
 SELECT COUNT(*) AS retired_refs,COUNT(DISTINCT source) AS unique_retired_refs FROM os_retired_transport
)
SELECT * FROM a CROSS JOIN m CROSS JOIN r
