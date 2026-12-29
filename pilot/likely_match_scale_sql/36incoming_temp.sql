CREATE TEMP TABLE lm_incoming AS
SELECT a.source,a.target,a.best.score,p.w,p.k,p.ts,p.block,p.account
FROM lm_rooted a JOIN lm_positions p ON p.ref=a.source
