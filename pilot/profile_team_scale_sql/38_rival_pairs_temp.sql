CREATE TEMP TABLE ct_rival_pairs AS
SELECT a.source,a.target AS a,b.target AS b,
 ARRAY(SELECT AS STRUCT l.qw AS aw,l.qk AS ak,l.qts AS ats,
  r.qw AS bw,r.qk AS bk,r.qts AS bts,l.common AS l_peers,r.common AS r_peers
  FROM UNNEST(a.witnesses) l CROSS JOIN UNNEST(b.witnesses) r WHERE l.qw!=r.qw) AS observations
FROM ct_shortlist a JOIN ct_shortlist b ON a.source=b.source AND a.target<b.target
WHERE a.tied_count BETWEEN 2 AND 8
