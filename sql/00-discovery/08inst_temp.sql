CREATE TEMP TABLE inst AS
SELECT w.id work_id, author_index,w.primary_topic.id topic,w.primary_location.source.id source_id,
 ARRAY(SELECT DISTINCT i.element.id FROM UNNEST(a.element.institutions.list) i WHERE NULLIF(TRIM(i.element.id),'') IS NOT NULL) institution_ids
FROM `singular-ally-404614.openalex_sept26.works_raw` w
JOIN raw_keys r ON w.id=r.work_id AND r.m=1
CROSS JOIN UNNEST(w.authorships.list) a WITH OFFSET author_index
