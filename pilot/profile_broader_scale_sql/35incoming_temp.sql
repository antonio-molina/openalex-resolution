CREATE TEMP TABLE os_incoming AS
SELECT p.w,p.k,p.ts,p.source,p.best.survivor AS target,p.best.target AS witness_ref,
 p.best.rule,p.best.witnesses,p.best.score,c.paper,c.account,c.block
FROM os_preferred p JOIN os_core c ON c.w=p.w AND c.k=p.k AND c.ts=p.ts AND c.ref=p.source
WHERE p.outcome='eligible'
