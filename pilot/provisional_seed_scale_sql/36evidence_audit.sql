SELECT COUNT(*) AS fragments,
 COUNTIF((r.aff='' AND r.team='') OR r.op='' OR a.w IS NULL OR b.w IS NULL
   OR a.w=b.w OR a.ref=b.ref
   OR NOT ((a.ref=r.old_ref AND b.ref=r.anchor_ref) OR (b.ref=r.old_ref AND a.ref=r.anchor_ref)
        OR (r.old_ref=r.anchor_ref AND (a.ref=r.anchor_ref OR b.ref=r.anchor_ref)))) AS bad_proof
FROM scale_routes r
LEFT JOIN scale_core a ON a.seed=r.seed AND a.w=r.lw AND a.k=r.lk
LEFT JOIN scale_core b ON b.seed=r.seed AND b.w=r.rw AND b.k=r.rk
