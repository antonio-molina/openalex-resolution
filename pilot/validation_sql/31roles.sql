SELECT w.id,w.updated_date ts,idx AS k,a.element.author_position AS position_label,
 a.element.is_corresponding AS corresponding
FROM `singular-ally-404614.openalex_sept26.works_raw` w
CROSS JOIN UNNEST(w.authorships.list) a WITH OFFSET idx
JOIN focus f ON f.id=w.id AND f.ts=w.updated_date AND f.k=idx
ORDER BY w.id,idx
