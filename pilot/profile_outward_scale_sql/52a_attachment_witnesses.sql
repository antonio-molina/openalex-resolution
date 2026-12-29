WITH witnesses AS (
 SELECT a.w,a.k,a.ts,a.source,a.target,a.witness_ref,w.w AS peer_w,w.k AS peer_k,w.ts AS peer_ts
 FROM os_attachments a CROSS JOIN UNNEST(a.witnesses) w
), membership AS (
 SELECT COUNT(*) AS witness_rows,
 COUNTIF(i.w IS NULL OR p.w IS NULL OR i.paper=p.paper OR a.source=a.target
      OR p.state!='grouped' OR COALESCE(m.target,p.ref)!=a.target) AS invalid
 FROM witnesses a LEFT JOIN os_core i ON i.w=a.w AND i.k=a.k AND i.ts=a.ts AND i.ref=a.source
 LEFT JOIN os_core p ON p.w=a.peer_w AND p.k=a.peer_k AND p.ts=a.peer_ts AND p.ref=a.witness_ref
 LEFT JOIN os_merges m ON m.source=p.ref
)
SELECT * FROM membership
