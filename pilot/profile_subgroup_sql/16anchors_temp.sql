CREATE TEMP TABLE sub_anchors AS
WITH wanted AS (
 SELECT DISTINCT g.block,g.kind,g.signal
 FROM sub_groups g JOIN sub_supported s USING(survivor)
), candidates AS (
 SELECT wanted_key.block,wanted_key.kind,wanted_key.signal,p.ref,p.w,p.k,p.ts,p.paper
 FROM sub_positions p JOIN sub_profiles s USING(ref)
 JOIN wanted wanted_key ON wanted_key.block=p.block AND
   IF(wanted_key.kind='affiliation',wanted_key.signal IN UNNEST(p.institutions),wanted_key.signal IN UNNEST(p.coauthors))
 WHERE p.state='grouped' AND s.safe
 QUALIFY ROW_NUMBER() OVER(PARTITION BY wanted_key.block,wanted_key.kind,wanted_key.signal,p.ref,p.paper ORDER BY p.ts DESC,p.w,p.k)=1
)
SELECT block,kind,signal,ref,ARRAY_AGG(STRUCT(w,k,ts,paper) ORDER BY ts DESC,w,k LIMIT 2) AS witnesses
FROM candidates GROUP BY block,kind,signal,ref HAVING COUNT(*)>=2
