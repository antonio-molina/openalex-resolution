CREATE TEMP TABLE ct_rival_pairs_wide AS
WITH capped AS (
 SELECT * FROM ct_shortlist WHERE tied_count>8
 QUALIFY ROW_NUMBER() OVER(PARTITION BY source ORDER BY
   (target_state='grouped') DESC,(t_account IS NOT NULL) DESC,target_n DESC,target)<=8
)
SELECT * FROM ct_rival_pairs
UNION ALL
SELECT a.source,a.target AS a,b.target AS b,
 ARRAY(SELECT AS STRUCT l.qw AS aw,l.qk AS ak,l.qts AS ats,
  r.qw AS bw,r.qk AS bk,r.qts AS bts,l.common AS l_peers,r.common AS r_peers
  FROM UNNEST(a.witnesses) l CROSS JOIN UNNEST(b.witnesses) r WHERE l.qw!=r.qw) AS observations
FROM capped a JOIN capped b ON a.source=b.source AND a.target<b.target
