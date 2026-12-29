CREATE TEMP TABLE group_members AS
WITH positioned AS (
 SELECT w.slice_end,w.work_id,w.source_updated_at,author_offset,code,w.group_refs_hex,
 COUNTIF(code IN ('P','W','X')) OVER(PARTITION BY w.work_id,w.source_updated_at ORDER BY author_offset) AS idx
 FROM release_work w
 CROSS JOIN UNNEST(SPLIT(w.dispositions,'')) code WITH OFFSET author_offset
 WHERE REGEXP_CONTAINS(w.dispositions,r'[PWX]')
)
SELECT slice_end,work_id,source_updated_at,author_offset,code,
 UPPER(SUBSTR(group_refs_hex,64*(idx-1)+1,64)) AS ref
FROM positioned WHERE code IN ('P','W','X')
