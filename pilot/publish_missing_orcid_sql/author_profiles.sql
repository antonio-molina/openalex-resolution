SELECT profile_ref,canonical_name,orcid,
       IF(replay_review_state IN ('held','hold_pending_indexed_doi_review'),'grouped_on_hold',profile_state)
           AS profile_state,
       origin_slice_end,works,authorships,first_year,last_year,by_year_json,aliases_json,
       CAST(NULL AS STRING) AS standalone_work_id,CAST(NULL AS TIMESTAMP) AS standalone_source_updated_at,
       CAST(NULL AS INT64) AS standalone_author_offset,CAST(NULL AS STRING) AS standalone_disposition
FROM `__DEST__.group_profiles`
UNION ALL
SELECT b.* REPLACE(COALESCE(u.reason_code,b.standalone_disposition) AS standalone_disposition)
FROM `__BASE__.author_profiles` b
LEFT JOIN `__DEST__.assignment_delta` d
  ON b.standalone_work_id=CONCAT('https://openalex.org/W',CAST(d.work_num AS STRING))
 AND b.standalone_source_updated_at=d.source_updated_at AND b.standalone_author_offset=d.author_offset
LEFT JOIN `__DEST__.unresolved_reasons` u
  ON b.standalone_work_id=u.work_id
 AND b.standalone_source_updated_at=u.source_updated_at AND b.standalone_author_offset=u.author_offset
WHERE b.standalone_work_id IS NOT NULL AND d.work_num IS NULL
