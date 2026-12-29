SELECT TO_JSON_STRING(STRUCT(c.w,c.k,c.ts,c.ref AS comparator_ref,c.state AS comparator_state,
 a.target,a.rule,a.explanation,r.outcome,r.best.target AS candidate,
 x.profile_ref AS final_profile,m.target AS candidate_merge_survivor)) AS payload
FROM os_core c LEFT JOIN os_attachments a ON a.w=c.w AND a.k=c.k AND a.ts=c.ts
LEFT JOIN os_decisions r ON r.w=c.w AND r.k=c.k AND r.ts=c.ts
LEFT JOIN os_final x ON x.w=c.w AND x.k=c.k AND x.ts=c.ts
LEFT JOIN os_merges m ON m.source=r.best.target
WHERE c.w=4210511356 AND c.k=5
