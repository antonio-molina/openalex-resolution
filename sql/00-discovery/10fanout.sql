WITH positions AS (
 SELECT work_id, author_index,n,m,COUNT(*) copies,
 COUNT(DISTINCT TO_JSON_STRING(STRUCT(openalex_author_id,raw_author_name,raw_orcid))) variants
 FROM core GROUP BY work_id,author_index,n,m
)
SELECT n,m,author_index IS NULL placeholder,COUNT(*) position_keys,
 COUNT(DISTINCT work_id) works,COUNTIF(copies>1) duplicate_keys,SUM(copies-1) extra_rows,
 MAX(copies) max_copies,COUNTIF(variants>1) conflicting_positions,
 COUNT(DISTINCT IF(variants>1,work_id,NULL)) conflicting_works,
 ARRAY_AGG(IF(variants>1,STRUCT(work_id,author_index),NULL) IGNORE NULLS ORDER BY work_id,author_index LIMIT 5) examples
FROM positions GROUP BY n,m,placeholder ORDER BY position_keys DESC
