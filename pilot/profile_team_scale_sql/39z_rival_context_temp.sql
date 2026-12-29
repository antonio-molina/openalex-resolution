CREATE TEMP TABLE ct_rival_context AS
WITH keys AS (
 SELECT w.aw AS w,w.ak AS k,w.ats AS ts FROM ct_rival_pairs_wide r CROSS JOIN UNNEST(observations) w
 UNION DISTINCT SELECT w.bw,w.bk,w.bts FROM ct_rival_pairs_wide r CROSS JOIN UNNEST(observations) w
)
SELECT p.w,p.k,p.ts,x.institutions,h.subfield
FROM keys p JOIN `__FEATURES__` x USING(w,k,ts) JOIN `__WORKS__` h USING(w,ts)
