CREATE TEMP TABLE ar_borrowed AS
WITH outward AS (
 SELECT src.profile_ref AS a,dst.profile_ref AS b,'outward matching' AS strategy,x.rule AS reason,
  CASE x.rule WHEN 'same_effective_orcid' THEN 100 WHEN 'openalex_id_with_context' THEN 72 ELSE 58 END AS strength,
  src.w AS aw,src.k AS ak,src.ts AS ats,dst.w AS bw,dst.k AS bk,dst.ts AS bts
 FROM `__OUTWARD__` x CROSS JOIN UNNEST(x.witnesses) h
 JOIN `__FINAL__` src ON src.w=x.w AND src.k=x.k AND src.ts=x.ts
 JOIN `__FINAL__` dst ON dst.w=h.w AND dst.k=h.k AND dst.ts=h.ts
 WHERE x.constraint_result='eligible' AND src.profile_ref!=dst.profile_ref
 QUALIFY ROW_NUMBER() OVER(PARTITION BY src.profile_ref,dst.profile_ref ORDER BY strength DESC,src.w DESC,dst.w DESC,src.k,dst.k)=1
), likely AS (
 SELECT src.profile_ref AS a,dst.profile_ref AS b,'likely-match' AS strategy,
  IF(e.same_account,'shared_effective_orcid',e.result) AS reason,
  CASE WHEN e.same_account THEN 100 WHEN e.same_id AND (e.team OR e.aff) THEN 73
   WHEN e.same_id THEN 46 WHEN e.team THEN 61 ELSE 52 END AS strength,
  src.w AS aw,src.k AS ak,src.ts AS ats,dst.w AS bw,dst.k AS bk,dst.ts AS bts
 FROM `__LIKELY__` e
 JOIN `__FINAL__` src ON src.w=e.witness.l.w AND src.k=e.witness.l.k AND src.ts=e.witness.l.ts
 JOIN `__FINAL__` dst ON dst.w=e.witness.r.w AND dst.k=e.witness.r.k AND dst.ts=e.witness.r.ts
 WHERE e.constraint_result='eligible' AND src.profile_ref!=dst.profile_ref AND (e.same_account OR e.same_id OR e.team OR e.aff)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY src.profile_ref,dst.profile_ref ORDER BY strength DESC,src.w DESC,dst.w DESC,src.k,dst.k)=1
)
SELECT * FROM outward UNION ALL SELECT * FROM likely
