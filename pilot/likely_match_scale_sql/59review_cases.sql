SELECT TO_JSON_STRING((SELECT AS STRUCT d.*,p.n AS current_target_bylines,
 p.state AS target_state,r.previous_state AS incoming_previous_state,
 r.previous_ref AS original_reference)) AS payload
FROM lm_report_cases d
LEFT JOIN lm_profiles p ON p.ref=d.target
LEFT JOIN lm_positions r ON r.ref=d.source AND r.w=d.incoming.w AND r.k=d.incoming.k AND r.ts=d.incoming.ts
ORDER BY panel,outcome,source
