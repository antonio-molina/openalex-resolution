SELECT COUNT(*) AS routes,SUM(IF(target_state='grouped',bylines,0)) AS attached_bylines,
 COUNTIF(previous_ref IS NULL OR target IS NULL OR proof IS NULL OR JSON_VALUE(proof,'$.operation') IS NULL
 OR JSON_VALUE(proof,'$.left.ts') IS NULL OR JSON_VALUE(proof,'$.right.ts') IS NULL
 OR JSON_VALUE(proof,'$.left.w')=JSON_VALUE(proof,'$.right.w')) AS invalid,
 ARRAY(SELECT AS STRUCT JSON_VALUE(decision,'$.reason') AS reason,COUNT(*) AS accounts
  FROM eq_account_decisions GROUP BY reason ORDER BY accounts DESC,reason) AS outcomes
FROM eq_account_draft
