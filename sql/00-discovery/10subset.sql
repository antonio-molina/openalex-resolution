WITH counts AS (
 SELECT work_id,COUNT(author_index) positions,COUNT(DISTINCT author_index) offsets_n,
 COUNTIF(author_index IS NOT NULL AND NOT(has_aff_row AND has_inst_row)) gaps
 FROM authorships_2026 GROUP BY work_id
)
SELECT COUNT(*) subset,COUNTIF(positions=0) empty_arrays,SUM(positions) positions,
 SUM(positions-offsets_n) extras,SUM(gaps) missing_side_rows,
 COUNTIF(positions IS DISTINCT FROM min_size) different_count,MAX(positions) longest,
 COUNTIF(positions=100) at_100, COUNTIF(positions<min_size) short_lists,
 SUM(min_size) declared, ARRAY_AGG(IF(positions IS DISTINCT FROM min_size, STRUCT(work_id,positions,min_size),NULL) IGNORE NULLS ORDER BY work_id LIMIT 10) examples
FROM counts JOIN raw_keys USING(work_id)
