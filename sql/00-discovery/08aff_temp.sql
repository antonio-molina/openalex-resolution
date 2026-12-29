CREATE TEMP TABLE aff AS
SELECT w.id work_id, author_index,
 ARRAY(SELECT DISTINCT x.element FROM UNNEST(a.element.raw_affiliation_strings.list) x WHERE NULLIF(TRIM(x.element),'') IS NOT NULL) raw_affiliations
FROM `singular-ally-404614.openalex_sept26.works_raw` w
JOIN raw_keys r ON w.id=r.work_id AND r.m=1
CROSS JOIN UNNEST(w.authorships.list) a WITH OFFSET author_index
