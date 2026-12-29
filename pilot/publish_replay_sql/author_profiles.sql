SELECT profile_ref,canonical_name,orcid,profile_state,origin_slice_end,works,authorships,
 first_year,last_year,by_year_json,aliases_json,standalone_work_id,standalone_source_updated_at,
 standalone_author_offset,standalone_disposition
FROM `__BASE__.author_profiles`
UNION ALL
SELECT a.profile_ref,NULL,NULL,'held',w.slice_end,1,1,EXTRACT(YEAR FROM w.publication_date),
 EXTRACT(YEAR FROM w.publication_date),NULL,NULL,w.work_id,w.source_updated_at,a.author_offset,a.disposition
FROM `__DEST__.doi_only_authorships` a JOIN `__DEST__.doi_only_works` w USING(work_id)
