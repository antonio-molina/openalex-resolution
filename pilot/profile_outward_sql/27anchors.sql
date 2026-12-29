WITH proposals AS (
 SELECT best.target AS ref,COUNTIF(outcome='newly_established') AS proposed,
 COUNT(DISTINCT IF(outcome='newly_established',source,NULL)) AS source_profiles,
 COUNT(*) AS best_route_comparisons
 FROM po_joint GROUP BY ref
)
SELECT a.ref,a.n AS published_bylines,a.size_stratum,a.account_stratum,
 IFNULL(p.proposed,0) AS proposed,IFNULL(p.source_profiles,0) AS source_profiles,
 IFNULL(p.best_route_comparisons,0) AS best_route_comparisons
FROM po_anchors a LEFT JOIN proposals p USING(ref)
ORDER BY proposed DESC,a.ref
