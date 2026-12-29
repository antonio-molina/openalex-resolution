CREATE TEMP TABLE os_core AS
SELECT MOD(b.w,4) AS shard,b.w,b.k,b.ts,COALESCE(m.b,b.ref) AS ref,
 CASE WHEN m.a IS NOT NULL AND m.target_state='grouped' THEN 'grouped' ELSE b.state END AS state,
 b.account,b.block,b.paper,FALSE AS held,b.ref AS previous_ref,b.state AS previous_state
FROM ar_base b LEFT JOIN ar_y01 m ON m.a=b.ref
