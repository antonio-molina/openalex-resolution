CREATE TEMP TABLE bp_frame AS
WITH refs AS (
 SELECT p.ref,p.account,p.n,seen.ref IS NOT NULL AS in_graph,
 CASE WHEN seen.ref IS NULL AND p.account IS NULL THEN 'outside_graph_missing_orcid'
  WHEN seen.ref IS NULL THEN 'outside_graph_effective_orcid'
  WHEN p.account IS NULL THEN 'in_graph_missing_orcid' ELSE 'in_graph_effective_orcid' END AS stratum
 FROM `__PROFILES__` p LEFT JOIN bp_seen seen USING(ref)
 WHERE p.state='provisional' AND p.aliases BETWEEN 1 AND 16
 QUALIFY ROW_NUMBER() OVER(PARTITION BY stratum ORDER BY FARM_FINGERPRINT(CONCAT('broader-byline-sample:',p.ref)),p.ref)
   <=CASE stratum WHEN 'outside_graph_missing_orcid' THEN 144 WHEN 'outside_graph_effective_orcid' THEN 36
      WHEN 'in_graph_missing_orcid' THEN 48 ELSE 32 END
)
SELECT b.w,b.k,b.ts,b.account,b.block,b.paper,q.ref,q.n,q.stratum
FROM `__BASE__` b LEFT JOIN `__MAP__` m ON m.source=b.ref
JOIN refs q ON q.ref=COALESCE(m.target,b.ref)
WHERE b.block IS NOT NULL
QUALIFY ROW_NUMBER() OVER(PARTITION BY q.ref ORDER BY FARM_FINGERPRINT(CONCAT(b.w,':',b.k)),b.w,b.k)=1
