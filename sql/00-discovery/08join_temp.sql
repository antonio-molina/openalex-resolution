CREATE TEMP TABLE authorships_2026 AS
SELECT c.work_id,c.author_index,c.openalex_author_id,c.raw_author_name,c.raw_orcid,c.normalized_name,
 c.raw_work_found,a.raw_affiliations,i.institution_ids,i.topic,i.source_id,
 a.work_id IS NOT NULL has_aff_row,i.work_id IS NOT NULL has_inst_row
FROM core c JOIN raw_keys r USING(work_id)
LEFT JOIN aff a USING(work_id,author_index)
LEFT JOIN inst i USING(work_id,author_index)
WHERE c.n=1 AND c.m=1 AND r.different_date=0 AND r.other_year=0
