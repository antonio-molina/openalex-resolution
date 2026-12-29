WITH members AS (
 SELECT g.survivor,ref FROM corrected_clusters g CROSS JOIN UNNEST(g.members) ref WHERE NOT ref_collision
), positions AS (
 SELECT m.survivor,b.w,b.account,b.explicit_hold,b.profile_state,IFNULL(h.clear_hold,FALSE) AS cleared,
  NULLIF(REGEXP_REPLACE(LOWER(TRIM(s.doi)),r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)',''),'') AS doi
 FROM members m JOIN corrected_corpus b ON b.profile_ref=m.ref JOIN `__SCOPE__` s USING(w,ts)
 LEFT JOIN corrected_hold_recheck h ON h.profile_ref=b.profile_ref
), observed AS (
 SELECT survivor,COUNT(*) AS n,COUNT(DISTINCT w) AS works,
  COUNTIF(doi IS NOT NULL)-COUNT(DISTINCT doi) AS duplicate_dois,
  COUNT(DISTINCT account) AS accounts,COUNTIF(explicit_hold OR (profile_state='grouped_on_hold' AND NOT cleared)) AS protected
 FROM positions GROUP BY survivor
)
SELECT COUNT(*) AS clusters,COALESCE(SUM(a.n),0) AS participating_bylines,
 COUNTIF(a.n IS DISTINCT FROM p.bylines OR a.n!=a.works OR a.duplicate_dois!=0
          OR a.accounts>1 OR a.protected>0) AS invalid_clusters
FROM corrected_profile_delta p LEFT JOIN observed a ON a.survivor=p.profile_ref
