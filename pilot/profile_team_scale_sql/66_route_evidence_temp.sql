CREATE TEMP TABLE ct_route_evidence AS
WITH links AS (
 SELECT r.source,r.source AS focal,r.target AS comparison FROM ct_final_routes r WHERE r.rule='unique_recurring_team'
 UNION DISTINCT
 SELECT r.source,r.focal,comparison FROM ct_final_routes r CROSS JOIN UNNEST([r.source,r.target]) comparison
 WHERE r.rule='competing_profiles_joined_and_byline_added' AND comparison!=r.focal
), standard_proofs AS (
 SELECT r.source,ARRAY_AGG(STRUCT(e.source AS a,e.target AS b,e.witnesses AS positions)
  ORDER BY shared_collaborators DESC,supporting_papers DESC,e.target LIMIT 8) AS attachments
 FROM links r JOIN ct_ranked e ON r.focal=e.source AND r.comparison=e.target
 WHERE e.status='eligible' GROUP BY r.source
), rival_proofs AS (
 SELECT r.source,ARRAY_AGG(STRUCT(d.a,d.b,d.direct_proof AS positions) ORDER BY d.a,d.b LIMIT 8) AS rival_merges
 FROM ct_final_routes r JOIN ct_rival_checked d ON r.focal=d.source
 WHERE r.rule IN ('competing_supported_subset','competing_profiles_joined_and_byline_added')
 AND d.status='eligible' AND ARRAY_LENGTH(d.direct_proof)>0
 AND (r.rule!='competing_supported_subset' OR (d.a,d.b)=(LEAST(r.source,r.target),GREATEST(r.source,r.target)))
 GROUP BY r.source
)
SELECT r.source,r.target,r.focal,r.rule,r.explanation,r.sources,s.attachments,m.rival_merges
FROM ct_final_routes r LEFT JOIN standard_proofs s USING(source) LEFT JOIN rival_proofs m USING(source)
