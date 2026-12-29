SELECT profile_ref,canonical_name,orcid,profile_state,origin_slice_end,works,authorships,
 first_year,last_year,by_year_json,aliases_json,
 CAST(NULL AS STRING) AS standalone_work_id,CAST(NULL AS TIMESTAMP) AS standalone_source_updated_at,
 CAST(NULL AS INT64) AS standalone_author_offset,CAST(NULL AS STRING) AS standalone_disposition
FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.group_profiles`
UNION ALL
SELECT profile_ref,NULL,NULL,profile_state,slice_end,1,1,IF(slice_end>=2025,slice_end,NULL),
 IF(slice_end>=2025,slice_end,NULL),NULL,NULL,work_id,source_updated_at,author_offset,disposition
FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.standalone_authorships`
