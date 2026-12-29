WITH selected AS (SELECT ref FROM UNNEST(JSON_VALUE_ARRAY(PARSE_JSON(__PILOT_REFS__))) ref),
 outcomes AS (
 SELECT s.ref,COUNT(DISTINCT IF(r.source=s.ref,r.target,NULL)) AS final_target_count,
  MAX(IF(r.source=s.ref,r.target,NULL)) AS final_target,
  MAX(IF(r.source=s.ref,r.rule,NULL)) AS final_rule,
  COUNT(DISTINCT IF(m.source=s.ref,CONCAT(m.a,':',m.b),NULL)) AS supporting_subsets
 FROM selected s LEFT JOIN ct_final_routes r ON r.source=s.ref OR r.focal=s.ref
 LEFT JOIN ct_rival_checked m ON m.source=s.ref AND ARRAY_LENGTH(m.direct_proof)>0 AND m.status='eligible'
 GROUP BY s.ref
)
SELECT * FROM outcomes ORDER BY ref
