WITH seen AS (
 SELECT a AS ref FROM ar_e__R__ UNION DISTINCT SELECT b FROM ar_e__R__
), directed AS (
 SELECT a AS ref,LOGICAL_OR(constraint_result='eligible') AS eligible FROM ar_e__R__ GROUP BY a
)
SELECT COUNT(*) AS provisional_profiles,COUNTIF(s.ref IS NOT NULL) AS anywhere_in_graph,
 COUNTIF(d.ref IS NOT NULL) AS has_outgoing_evaluated_edge,
 COUNTIF(d.eligible) AS has_outgoing_eligible_edge,
 COUNTIF(s.ref IS NULL) AS outside_evaluated_graph
FROM ar_p__P__ p LEFT JOIN seen s USING(ref) LEFT JOIN directed d USING(ref)
WHERE p.state='provisional'
