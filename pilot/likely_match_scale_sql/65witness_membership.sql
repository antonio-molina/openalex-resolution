SELECT COUNT(*) AS route_witnesses,COUNTIF(s.w IS NULL OR t.w IS NULL OR s.w=t.w OR s.paper=t.paper) AS invalid
FROM lm_routes r
LEFT JOIN lm_positions s ON s.ref=r.source AND s.w=r.witness.l.w AND s.k=r.witness.l.k AND s.ts=r.witness.l.ts
LEFT JOIN lm_positions t ON t.ref=r.witness_profile AND t.w=r.witness.r.w AND t.k=r.witness.r.k AND t.ts=r.witness.r.ts
