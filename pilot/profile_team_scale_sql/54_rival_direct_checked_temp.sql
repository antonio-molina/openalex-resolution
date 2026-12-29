CREATE TEMP TABLE ct_rival_checked AS
WITH observations AS (
 SELECT r.source,r.a,r.b,w.*,
  ARRAY(SELECT x FROM UNNEST(w.l_peers) x WHERE x IN UNNEST(w.r_peers) ORDER BY x) AS cross_team
 FROM ct_rival_pairs_wide r CROSS JOIN UNNEST(r.observations) w
 JOIN ct_rival_context l ON (l.w,l.k,l.ts)=(w.aw,w.ak,w.ats)
 JOIN ct_rival_context t ON (t.w,t.k,t.ts)=(w.bw,w.bk,w.bts)
 WHERE l.subfield=t.subfield OR EXISTS(SELECT 1 FROM UNNEST(l.institutions) i WHERE i IN UNNEST(t.institutions))
), direct AS (
 SELECT source,a,b,ARRAY_AGG(STRUCT(aw,ak,ats,bw,bk,bts,cross_team)
  ORDER BY aw DESC,bw DESC LIMIT 4) AS direct_proof
 FROM observations WHERE ARRAY_LENGTH(cross_team)>=2 GROUP BY source,a,b
)
SELECT r.source,r.a,r.b,g.status,IFNULL(d.direct_proof,[]) AS direct_proof
FROM ct_rival_pairs_wide r JOIN ct_rival_guards_wide g USING(a,b) LEFT JOIN direct d USING(source,a,b)
