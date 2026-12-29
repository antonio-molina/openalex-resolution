CREATE TEMP TABLE institution_review AS
WITH packed AS (
 SELECT work_num,STRING_AGG(CONCAT(
  CAST(author_offset AS STRING),'|',ARRAY_TO_STRING(ARRAY(SELECT CAST(x AS STRING) FROM UNNEST(raw_offsets) x),','),
  '|',ARRAY_TO_STRING(ARRAY(SELECT CAST(x AS STRING) FROM UNNEST(linked_offsets) x),','),
  '|',reason,'|',IFNULL(proposal,''),'|',
  IF(proposal IS NULL,ARRAY_TO_STRING(ARRAY(SELECT id FROM UNNEST(candidates) id WHERE REGEXP_CONTAINS(id,r'^I[0-9]+$')),','),'')
 ),'\x3b' ORDER BY author_offset,raw_offsets[SAFE_OFFSET(0)],linked_offsets[SAFE_OFFSET(0)]) AS affiliations
 FROM affiliation_decisions GROUP BY work_num
)
SELECT w.work_num,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',w.source_updated_at,'UTC') AS source_updated_at,
 LENGTH(w.dispositions) AS authorships,IFNULL(p.affiliations,'') AS affiliations
FROM scope_work w LEFT JOIN packed p USING(work_num)
WHERE w.eligible
