CREATE TEMP TABLE ef_joint AS
WITH choices AS (
 SELECT DISTINCT control_ref AS source,best.target
 FROM ef_choices WHERE initial_result='eligible'
), disagreement AS (
 SELECT source FROM choices GROUP BY source HAVING COUNT(*)>1
), routed AS (
 SELECT c.* FROM choices c LEFT JOIN disagreement d USING(source) WHERE d.source IS NULL
), directed AS (
 SELECT DISTINCT a.source,b.source AS peer,a.target
 FROM routed a JOIN routed b ON a.target=b.target AND a.source!=b.source
), work_collisions AS (
 SELECT DISTINCT d.source,d.peer FROM directed d
 JOIN ef_positions a ON a.ref=d.source JOIN ef_positions b ON b.ref=d.peer AND (a.w=b.w OR a.paper=b.paper)
), separations AS (
 SELECT DISTINCT LEAST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS a,
                 GREATEST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS b
 FROM `__MANUAL__` m LEFT JOIN `__ROUTES__` a ON m.a=a.source
 LEFT JOIN `__ROUTES__` b ON m.b=b.source
), joint_block AS (
 SELECT DISTINCT d.source FROM directed d JOIN ef_history a ON a.ref=d.source JOIN ef_history b ON b.ref=d.peer
 LEFT JOIN work_collisions c USING(source,peer)
 LEFT JOIN separations s ON s.a=LEAST(d.source,d.peer) AND s.b=GREATEST(d.source,d.peer)
 WHERE c.source IS NOT NULL OR s.a IS NOT NULL OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
 OR likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))!='compatible'
)
SELECT c.*,CASE WHEN c.initial_result!='eligible' THEN c.initial_result
 WHEN d.source IS NOT NULL THEN 'competing_targets_within_source'
 WHEN j.source IS NOT NULL THEN 'conflicting_incoming_groups'
 ELSE 'newly_established' END AS result
FROM ef_choices c LEFT JOIN disagreement d ON d.source=c.control_ref LEFT JOIN joint_block j ON j.source=c.control_ref
