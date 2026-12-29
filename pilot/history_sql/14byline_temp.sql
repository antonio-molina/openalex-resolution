CREATE TEMP TABLE byline AS
SELECT w.id, w.updated_date ts,
 ARRAY(SELECT AS STRUCT a.element.raw_author_name raw_name,a.element.raw_orcid raw_orcid,
 a.element.author.id seed FROM UNNEST(w.authorships.list) a WITH OFFSET k ORDER BY k) authors
FROM `singular-ally-404614.openalex_sept26.works_raw` w
WHERE id IN (SELECT id FROM keys_in_scope UNION DISTINCT SELECT work_id FROM published_work)
