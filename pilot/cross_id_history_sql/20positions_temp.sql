CREATE TEMP TABLE xhist_positions AS
WITH wanted AS (
 SELECT DISTINCT ref FROM xhist_candidate_refs r,UNNEST(r.candidates) ref
 WHERE NOT EXISTS(SELECT 1 FROM UNNEST(r.candidates) p JOIN xhist_candidate_sizes g ON g.ref=p WHERE g.bylines>180)
)
SELECT DISTINCT c.w,c.k,c.ts,c.ref,c.state,c.account,c.explicit_hold,c.block
FROM xhist_corpus c LEFT JOIN wanted u USING(ref) LEFT JOIN xhist_frame f USING(w,k,ts)
WHERE u.ref IS NOT NULL OR f.w IS NOT NULL
