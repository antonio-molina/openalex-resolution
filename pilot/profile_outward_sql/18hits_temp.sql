CREATE TEMP TABLE po_hits AS
SELECT p.w,p.k,p.ts,p.ref AS source,a.ref AS target,p.block,a.block AS ablock,
 a.w AS aw,a.k AS ak,a.ts AS ats,a.paper AS apaper,a.ref AS original_ref,
 LOGICAL_OR(IFNULL(p.account=a.account,FALSE)) AS same_account,
 LOGICAL_OR(IFNULL(p.seed=a.seed AND p.seed>0,FALSE)) AS same_id,
 ARRAY_AGG(DISTINCT IF(ENDS_WITH(p.kind,'_aff'),p.signal,NULL) IGNORE NULLS) AS aff,
 ARRAY_AGG(DISTINCT IF(ENDS_WITH(p.kind,'_team'),p.signal,NULL) IGNORE NULLS) AS team,
 LOGICAL_OR(IFNULL(p.subfield=a.subfield,FALSE)) AS common_subfield,
 LOGICAL_OR(IFNULL(p.topic=a.topic,FALSE)) AS common_topic,
 LOGICAL_OR(IFNULL(ABS(p.year-a.year)<=5,FALSE)) AS close_years
FROM po_postings p JOIN po_anchor_keys a USING(kind,token,signal)
WHERE p.state='provisional' AND p.w!=a.w AND p.paper!=a.paper AND p.ref!=a.ref
GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12
