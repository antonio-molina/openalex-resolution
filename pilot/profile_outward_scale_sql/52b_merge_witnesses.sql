WITH witnesses AS (
 SELECT m.source,m.target,m.a,m.b,w.l,w.h
 FROM os_merges m CROSS JOIN UNNEST(m.witnesses) w
), membership AS (
 SELECT COUNT(*) AS merge_witness_rows,COUNTIF(l.w IS NULL OR r.w IS NULL OR l.paper=r.paper) AS invalid_merge
 FROM witnesses m LEFT JOIN os_core l ON l.w=m.l.w AND l.k=m.l.k AND l.ts=m.l.ts AND l.ref=m.a
 LEFT JOIN os_core r ON r.w=m.h.w AND r.k=m.h.k AND r.ts=m.h.ts AND r.ref=m.b
)
SELECT * FROM membership
