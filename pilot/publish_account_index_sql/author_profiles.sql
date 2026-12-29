SELECT profile_ref,canonical_name,orcid,
       IF(replay_review_state IN ('held','hold_pending_indexed_doi_review'),'grouped_on_hold',profile_state) AS profile_state,
       origin_slice_end,works,authorships,first_year,last_year,by_year_json,aliases_json,
       CAST(NULL AS STRING) AS standalone_work_id,CAST(NULL AS TIMESTAMP) AS standalone_source_updated_at,
       CAST(NULL AS INT64) AS standalone_author_offset,CAST(NULL AS STRING) AS standalone_disposition
FROM `__DEST__.group_profiles`
UNION ALL
SELECT * FROM `__DEST__.provisional_profiles`
