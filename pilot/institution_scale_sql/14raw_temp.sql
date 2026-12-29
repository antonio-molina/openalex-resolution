CREATE TEMP TABLE raw_evidence AS
SELECT k.work_num,author_idx AS author_offset,idx AS original_offset,x.element AS raw
FROM `singular-ally-404614.openalex_sept26.works_raw` w JOIN eligible_keys k
 ON w.id=CONCAT('https://openalex.org/W',CAST(k.work_num AS STRING)) AND w.updated_date=k.source_updated_at
CROSS JOIN UNNEST(w.authorships.list) a WITH OFFSET author_idx
CROSS JOIN UNNEST(a.element.raw_affiliation_strings.list) x WITH OFFSET idx
