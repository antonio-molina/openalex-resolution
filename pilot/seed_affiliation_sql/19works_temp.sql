CREATE TEMP TABLE p2_works AS
SELECT DISTINCT p.w,p.ts
FROM p2_inventory p JOIN p2_seeds s USING(seed)
WHERE p.gate='eligible' AND s.eligible_targets>0 AND s.eligible_anchors>0
