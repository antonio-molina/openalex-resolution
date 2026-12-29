CREATE TEMP TABLE po_joint AS
WITH contenders AS (
 SELECT DISTINCT source,best.target FROM po_choices WHERE initial_result='eligible'
), disagreement AS (
 SELECT source FROM contenders GROUP BY source HAVING COUNT(*)>1
), routed AS (
 SELECT c.* FROM contenders c LEFT JOIN disagreement d USING(source) WHERE d.source IS NULL
), directed AS (
 SELECT a.source,b.source AS peer,a.target
 FROM routed a JOIN routed b ON a.target=b.target AND a.source!=b.source
), work_collisions AS (
 SELECT DISTINCT d.source,d.peer FROM directed d JOIN po_positions a ON a.ref=d.source
 JOIN po_positions b ON b.ref=d.peer AND (a.w=b.w OR a.paper=b.paper)
), separations AS (
 SELECT DISTINCT LEAST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS a,
                 GREATEST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS b
 FROM `__MANUAL__` m LEFT JOIN `__ROUTES__` a ON m.a=a.source
 LEFT JOIN `__ROUTES__` b ON m.b=b.source
), history AS (
 SELECT ref,MAX(account) AS account,ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 17) AS names
 FROM po_positions GROUP BY ref
), joint_block AS (
 SELECT DISTINCT d.source FROM directed d JOIN history a ON a.ref=d.source JOIN history b ON b.ref=d.peer
 LEFT JOIN work_collisions c USING(source,peer)
 LEFT JOIN separations s ON s.a=LEAST(d.source,d.peer) AND s.b=GREATEST(d.source,d.peer)
 WHERE c.source IS NOT NULL OR s.a IS NOT NULL OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
 OR likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))!='compatible'
)
SELECT c.*,CASE WHEN c.initial_result!='eligible' THEN c.initial_result
 WHEN d.source IS NOT NULL THEN 'competing_routes_within_source'
 WHEN j.source IS NOT NULL THEN 'conflicting_incoming_groups'
 ELSE 'newly_established' END AS outcome
FROM po_choices c LEFT JOIN disagreement d USING(source) LEFT JOIN joint_block j USING(source)
