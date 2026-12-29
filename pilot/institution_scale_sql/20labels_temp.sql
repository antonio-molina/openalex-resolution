CREATE TEMP TABLE institution_labels AS
WITH normalized AS (
 SELECT id,TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(name,NFKC),r'[^\p{L}\p{N}]+',' ')) AS label
 FROM institution_catalog
 CROSS JOIN UNNEST(ARRAY_CONCAT([IFNULL(display_name,'')],aliases)) name
)
SELECT DISTINCT id,label,
 IF(STRPOS(label,' ')>0 AND LENGTH(label)>=8,
  ARRAY_TO_STRING(ARRAY_SLICE(SPLIT(label,' '),0,1),' '),NULL) AS anchor
FROM normalized WHERE LENGTH(label)>=5
