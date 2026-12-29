SELECT work_num,work_id,source_updated_at,byline_size,claim_offset,author_offset,raw_affiliation_offsets,
 linked_affiliation_offsets,reason_code,institution_id,affiliation_state,reason,candidate_institution_ids
FROM `__INSTITUTIONS__.affiliation_decisions`
UNION ALL
SELECT CAST(REGEXP_EXTRACT(w.work_id,r'/W([0-9]+)$') AS INT64),w.work_id,w.source_updated_at,w.authors_count,
 ROW_NUMBER() OVER(PARTITION BY w.work_id ORDER BY h.author_offset,h.affiliation_offset)-1,
 h.author_offset,[h.affiliation_offset],ARRAY<INT64>[],'T',CAST(NULL AS STRING),'held',h.disposition,ARRAY<STRING>[]
FROM `__DEST__.doi_only_affiliation_holds` h JOIN `__DEST__.doi_only_works` w USING(work_id)
