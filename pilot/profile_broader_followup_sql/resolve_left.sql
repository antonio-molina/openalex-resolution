CREATE TEMP TABLE ar_left_proofs AS
SELECT p.ref AS a,e.* EXCEPT(a)
FROM ar_proofs e JOIN ar_base p ON p.w=e.aw AND p.k=e.ak AND p.ts=e.ats
