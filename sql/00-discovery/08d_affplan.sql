SELECT e.work_id, w.id IS NOT NULL raw_work_found, w.publication_date, w.publication_year,
 a.element.raw_affiliation_strings.list raw_affiliations
FROM (SELECT id work_id FROM `singular-ally-404614.openalex_sept26.works`
 WHERE publicationDate BETWEEN '2026-01-01' AND '2026-12-31') e
LEFT JOIN `singular-ally-404614.openalex_sept26.works_raw` w ON e.work_id=w.id
LEFT JOIN UNNEST(w.authorships.list) a WITH OFFSET author_index ON TRUE
