CREATE TEMP TABLE ct_rival_direct AS
SELECT r.source,r.a,r.b,g.status,
 ARRAY(SELECT AS STRUCT w.aw,w.ak,w.ats,w.bw,w.bk,w.bts,
  ARRAY(SELECT x FROM UNNEST(w.l_peers) x WHERE x IN UNNEST(w.r_peers) ORDER BY x) AS cross_team
 FROM UNNEST(r.observations) w
 WHERE (SELECT COUNT(*) FROM UNNEST(w.l_peers) x WHERE x IN UNNEST(w.r_peers))>=2
 ORDER BY w.aw DESC,w.bw DESC LIMIT 4) AS direct_proof
FROM ct_rival_pairs r JOIN ct_rival_guards g USING(a,b)
