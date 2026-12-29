SELECT p.profile_ref,COALESCE(NULLIF(TRIM(n.raw_name),''),'Unknown author') AS canonical_name,
       CAST(NULL AS STRING) AS orcid,'provisional' AS profile_state,CAST(NULL AS INT64) AS origin_slice_end,
       p.works,p.works AS authorships,p.first_year,p.last_year,p.by_year_json,
       '[]' AS aliases_json,
       IF(p.works=1,CONCAT('https://openalex.org/W',CAST(p.anchor.w AS STRING)),NULL) AS standalone_work_id,
       IF(p.works=1,p.anchor.ts,NULL) AS standalone_source_updated_at,
       IF(p.works=1,p.anchor.k,NULL) AS standalone_author_offset,
       IF(p.works=1,'provisional_singleton',NULL) AS standalone_disposition
FROM `__DEST__.provisional_index` p JOIN `__DEST__.provisional_names` n
  ON p.anchor.w=n.w AND p.anchor.k=n.k AND p.anchor.ts=n.ts
