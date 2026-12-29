CREATE TEMP TABLE scale_bylines AS
SELECT c.seed,c.ts,STRUCT(
 CAST(c.w AS FLOAT64) AS w,CAST(c.k AS FLOAT64) AS k,CAST(s.y AS FLOAT64) AS y,
 TO_HEX(c.ref) AS ref,CAST(c.profile_size AS FLOAT64) AS size,c.account,
 n.names[OFFSET(c.k)] AS name,s.doi,
 (c.held OR c.repeated OR COUNT(*) OVER(PARTITION BY c.w,c.seed)>1
  OR CAST(c.k AS FLOAT64) IN UNNEST(g.guarded_offsets)) AS guard,
 a.affiliations[OFFSET(c.k)].raw AS affiliations,
 ARRAY(SELECT AS STRUCT n.names[OFFSET(t.k)] AS name,t.block,t.account,CAST(t.frequency AS FLOAT64) AS frequency
  FROM UNNEST(ct.members) t WHERE t.k!=c.k ORDER BY t.k) AS team
) AS feature
FROM scale_core c JOIN `__SCOPE__` s USING(w,ts)
JOIN scale_raw_names n USING(w) JOIN scale_raw_affiliations a USING(w)
JOIN scale_name_flags g USING(w) LEFT JOIN scale_teams ct USING(w)
