WITH dates AS (
 SELECT id, COUNTIF(ts<TIMESTAMP '2026-06-27') before_cut,COUNTIF(ts>=TIMESTAMP '2026-06-27') after_cut
 FROM versions GROUP BY id
)
SELECT before_cut,after_cut,COUNT(*) ids FROM dates GROUP BY before_cut,after_cut ORDER BY ids DESC
