CREATE TEMP TABLE ar_evidence AS
SELECT e.a,p.ref AS b,e.* EXCEPT(a,b)
FROM ar_left_proofs e JOIN ar_base p ON p.w=e.bw AND p.k=e.bk AND p.ts=e.bts
WHERE p.ref!=e.a
QUALIFY ROW_NUMBER() OVER(PARTITION BY e.a,p.ref,e.strategy ORDER BY strength DESC,e.aw DESC,e.bw DESC,e.ak,e.bk)<=3
