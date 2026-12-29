CREATE TEMP TABLE rule_profile_works AS
SELECT p.profile,p.w,p.k,p.y,p.block,w.doi,w.ts
FROM rule_positions p JOIN work_scope w ON p.w=w.w WHERE p.profile IS NOT NULL
