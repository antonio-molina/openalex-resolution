SELECT e.w AS work_num,CAST(e.source_updated_at AS TIMESTAMP) AS source_updated_at,e.k AS author_offset,
       e.publication_year,e.profile_ref,e.existing_group,e.normalized_name,
       r.authors[OFFSET(e.k)].name AS raw_name,e.peer_w,e.peer_k,
       CAST(e.peer_source_updated_at AS TIMESTAMP) AS peer_source_updated_at,
       e.rule,e.collaborators_json,e.affiliation_offset,e.peer_affiliation_offset,
       e.openalex_candidate_hint,e.reason_code,e.explanation
FROM `__EXPORT__` e JOIN `__RAW_CORE__` r USING(w)
