CREATE TEMP TABLE linked_ids AS
SELECT k.work_num,author_idx AS author_offset,idx AS original_offset,
 ARRAY(SELECT i.element FROM UNNEST(x.element.institution_ids.list) i WHERE i.element IS NOT NULL) AS ids
FROM `singular-ally-404614.openalex_sept26.works_raw` w JOIN eligible_keys k
 ON w.id=CONCAT('https://openalex.org/W',CAST(k.work_num AS STRING)) AND w.updated_date=k.source_updated_at
CROSS JOIN UNNEST(w.authorships.list) a WITH OFFSET author_idx
CROSS JOIN UNNEST(a.element.affiliations.list) x WITH OFFSET idx
