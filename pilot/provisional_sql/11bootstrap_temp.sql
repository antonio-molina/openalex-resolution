CREATE TEMP TABLE provisional_profiles AS
SELECT CONCAT('scitility-provisional:',LOWER(TO_HEX(SHA256(TO_JSON_STRING(STRUCT(
         author_offset AS author_offset,'__WORK__' AS snapshot,
         FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',source_updated_at,'UTC') AS source_updated_at,
         work_id AS work_id)))))) AS profile_ref,
       work_id,source_updated_at,author_offset,profile_ref AS previous_ref,profile_state AS previous_state,
       'provisional' AS profile_state,FALSE AS hold,FALSE AS automatic_anchor_eligible,
       'catalog_recheck_pending' AS reason_code
FROM `__BASE__.authorship_assignments`
WHERE profile_state IN ('unresolved','held')
