CREATE TEMP TABLE core AS
SELECT e.work_id, e.n, r.m, w.id IS NOT NULL raw_work_found,
 author_index, NULLIF(TRIM(a.element.author.id),'') openalex_author_id,
 a.element.raw_author_name, a.element.raw_orcid,
 NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(a.element.raw_author_name,NFKC),r'\s+',' ')),'') normalized_name
FROM eligible e LEFT JOIN raw_keys r USING(work_id)
LEFT JOIN `singular-ally-404614.openalex_sept26.works_raw` w ON e.work_id=w.id
LEFT JOIN UNNEST(w.authorships.list) a WITH OFFSET author_index ON TRUE
