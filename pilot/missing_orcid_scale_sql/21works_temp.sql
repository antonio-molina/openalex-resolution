CREATE TEMP TABLE m_pair_works AS
SELECT s.w,s.ts
FROM work_scope s JOIN (SELECT w1 AS w FROM m_pairs UNION DISTINCT SELECT w2 FROM m_pairs) p USING(w)
