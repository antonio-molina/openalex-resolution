CREATE TEMP TABLE subgroup_panel AS
WITH sampled AS (
 SELECT f.account,f.refs,f.positions,f.provisionals,f.established,
  CASE WHEN f.refs<=4 THEN '02-04' WHEN f.refs<=12 THEN '05-12'
       WHEN f.refs<=40 THEN '13-40' ELSE '41-128' END AS stratum
 FROM `__OLDFRAME__` f JOIN `__OLDDECISIONS__` d USING(account)
 WHERE JSON_VALUE(d.decision,'$.reason')='provisional_component_has_an_unsupported_bridge'
), ranked AS (
 SELECT * FROM sampled
 QUALIFY ROW_NUMBER() OVER(PARTITION BY stratum ORDER BY FARM_FINGERPRINT(CONCAT('bridge-subgroups-v1:',account)),account)<=40
)
SELECT f.account,'account_bound' AS cohort,'original_bound' AS stratum,f.refs AS old_refs,f.positions AS old_positions
FROM `__OLDFRAME__` f WHERE f.provisionals>0 AND (f.refs>128 OR f.positions>1024)
UNION ALL SELECT account,'bridge_pilot',stratum,refs,positions FROM ranked
