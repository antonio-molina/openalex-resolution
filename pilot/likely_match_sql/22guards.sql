WITH participants AS (
 SELECT f.id,f.ref,f.w,f.k,f.paper,f.stratum,t.ref AS candidate
 FROM likely_focal f JOIN likely_nominees t USING(id)
 WHERE f.ref!=t.ref OR f.stratum IN ('former_hold','masked_control')
), source AS (
 SELECT x.*,p.w AS work,p.paper AS publication,p.k AS offset
 FROM participants x JOIN likely_members p USING(ref)
 WHERE x.stratum NOT IN ('former_hold','masked_control') OR (p.w=x.w AND p.k=x.k)
)
SELECT TO_JSON_STRING(STRUCT(s.id,s.candidate,COUNTIF(s.work=q.w AND s.offset!=q.k)>0 AS distinct_positions,
 COUNTIF(s.publication=q.paper)>0 AS publication_overlap)) AS payload
FROM source s JOIN likely_members q ON q.ref=s.candidate AND (q.paper=s.publication OR q.w=s.work)
GROUP BY s.id,s.candidate
