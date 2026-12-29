WITH all_pairs AS (
 SELECT 'raw' surface,older.src prev,newer.src curr,older.sid prev_id,newer.sid curr_id FROM pairs
 UNION ALL
 SELECT 'works',a.src,b.src,a.sid,b.sid
 FROM projected a JOIN projected b USING(id) WHERE a.ts<b.ts
)
SELECT surface,prev,curr,COUNT(*) ids,
 COUNTIF(prev_id=curr_id) same_known_source,COUNTIF(prev_id!=curr_id) different_known_source,
 COUNTIF(prev_id IS NULL OR curr_id IS NULL) incomplete_source_ids
FROM all_pairs GROUP BY surface,prev,curr ORDER BY surface,ids DESC,prev,curr
