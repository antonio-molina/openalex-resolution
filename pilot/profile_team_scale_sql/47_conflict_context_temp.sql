CREATE TEMP TABLE ct_conflict_context AS
WITH keys AS (
 SELECT w.w,w.k,w.ts FROM ct_conflict_observations r CROSS JOIN UNNEST(witnesses) w
 UNION DISTINCT SELECT w.qw,w.qk,w.qts FROM ct_conflict_observations r CROSS JOIN UNNEST(witnesses) w
)
SELECT p.w,p.k,p.ts,x.institutions,h.subfield,h.topic,h.year
FROM keys p JOIN `__FEATURES__` x USING(w,k,ts) JOIN `__WORKS__` h USING(w,ts)
