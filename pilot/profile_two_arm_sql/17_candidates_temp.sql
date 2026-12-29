CREATE TEMP TABLE ta_candidates AS
WITH leads AS (
 SELECT 'team' AS arm,p.profile_ref AS source,p.w,p.k,p.ts,p.block,p.paper,
  l.other_w,l.other_ts,p.block AS lookup_name,l.peer_pairs,TO_JSON_STRING(l.witnesses) AS team,
  CAST(NULL AS STRING) AS alias,CAST(NULL AS TIMESTAMP) AS earlier
 FROM ta_panel p JOIN ta_team_links l USING(w,ts)
 WHERE NOT p.abbreviated
 UNION ALL
 SELECT 'alias',p.profile_ref,p.w,p.k,p.ts,p.block,p.paper,
  CAST(NULL AS INT64),CAST(NULL AS TIMESTAMP),a.alias,0,CAST(NULL AS STRING),a.alias_raw,a.earlier
 FROM ta_panel p JOIN ta_aliases a USING(profile_ref,w,k,ts)
)
SELECT l.* EXCEPT(other_w,other_ts,lookup_name),q.profile_ref AS target,
 q.w AS qw,q.k AS qk,q.ts AS qts,q.block AS qblock,q.paper AS qpaper,
 q.state AS target_state,q.account AS target_account
FROM leads l JOIN `__FINAL__` q ON l.lookup_name=q.block
  AND (l.arm='alias' OR (q.w,q.ts)=(l.other_w,l.other_ts))
WHERE l.source!=q.profile_ref AND l.w!=q.w AND l.paper!=q.paper
QUALIFY arm='team' OR COUNT(DISTINCT target) OVER(PARTITION BY arm,source,l.w,l.k,l.ts)<=25
