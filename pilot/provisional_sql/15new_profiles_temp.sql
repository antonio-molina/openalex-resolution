CREATE TEMP TABLE journal_priority_new_profiles AS
SELECT CONCAT('scitility-provisional:',LOWER(TO_HEX(SHA256(TO_JSON_STRING(STRUCT(
         author_offset AS author_offset,'__WORK__' AS snapshot,
         FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',source_updated_at,'UTC') AS source_updated_at,
         work_id AS work_id)))))) AS profile_ref,
       work_id,source_updated_at,author_offset,CAST(NULL AS STRING) AS previous_ref,
       CAST(NULL AS STRING) AS previous_state,'provisional' AS profile_state,FALSE AS hold,
       FALSE AS automatic_anchor_eligible,'catalog_recheck_pending' AS reason_code,
       a.element.raw_author_name AS raw_name
FROM journal_priority_new_works n JOIN `__WORK__` w
  ON n.work_id=w.id AND n.source_updated_at=w.updated_date
CROSS JOIN UNNEST(w.authorships.list) a WITH OFFSET author_offset
