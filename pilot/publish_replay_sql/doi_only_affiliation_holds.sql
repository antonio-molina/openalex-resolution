SELECT w.work_id,w.source_updated_at,a.author_offset,
 CAST(JSON_VALUE(claim,'$.affiliation_offset') AS INT64) AS affiliation_offset,
 JSON_VALUE(claim,'$.raw') AS raw_affiliation,
 'hold_identity_and_indexed_doi_review' AS disposition
FROM `__DEST__.doi_only_authorships` a JOIN `__DEST__.doi_only_works` w USING(work_id)
CROSS JOIN UNNEST(JSON_QUERY_ARRAY(a.raw_affiliations_json)) AS claim
