CREATE TEMP TABLE author_fields AS
SELECT id,updated_date ts,
 ARRAY(SELECT AS STRUCT a.element.raw_author_name nm,a.element.raw_orcid oc FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k) items
FROM `singular-ally-404614.openalex_sept26.works_raw`
WHERE id IN (SELECT id FROM trial)
