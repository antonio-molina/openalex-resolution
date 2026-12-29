CREATE TEMP TABLE affiliation_decisions AS
WITH unique_orgs AS (
 SELECT id FROM institution_catalog GROUP BY id HAVING COUNT(*)=1
), evaluated AS (
 SELECT c.work_num,c.author_offset,c.raw,c.raw_offsets,c.linked_offsets,c.candidates,g.id,
 CASE
  WHEN c.normalized='' THEN 'M'
  WHEN c.group_held OR c.position_held THEN 'H'
  WHEN c.sensitive THEN 'T'
  WHEN ARRAY_LENGTH(c.source_ids)>0 AND ARRAY_LENGTH(ARRAY_CONCAT(c.named,c.literal_ror))>0
    AND NOT EXISTS(SELECT 1 FROM UNNEST(c.source_ids) i WHERE i IN UNNEST(ARRAY_CONCAT(c.named,c.literal_ror))) THEN 'D'
  WHEN ARRAY_LENGTH(c.candidates)>1 THEN 'C'
  WHEN g.id IN UNNEST(c.literal_ror) THEN 'R'
  WHEN g.id IN UNNEST(c.source_ids) AND g.id IN UNNEST(c.named) THEN 'L'
  WHEN g.id IN UNNEST(c.exact) AND STRPOS(c.normalized,' ')>0 THEN 'E'
  WHEN g.id IN UNNEST(c.supported) AND g.id IN UNNEST(ARRAY_CONCAT(c.named,c.bridges)) THEN 'O'
  ELSE 'U'
 END AS reason
 FROM candidate_sets c
 LEFT JOIN unique_orgs g ON ARRAY_LENGTH(c.candidates)=1 AND g.id=c.candidates[SAFE_OFFSET(0)]
)
SELECT * EXCEPT(id),IF(reason IN ('R','L','E','O'),id,NULL) AS proposal
FROM evaluated
