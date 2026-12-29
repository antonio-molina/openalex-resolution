CREATE TEMP TABLE bp_events_adaptive AS
SELECT p.w,p.k,p.ts,p.ref AS source,r.target,p.state AS old_state,r.rule,r.explanation,r.proof_json,r.phase
FROM `__ADAPT_BASE__` p JOIN bp_adaptive_last r ON r.source=p.ref
