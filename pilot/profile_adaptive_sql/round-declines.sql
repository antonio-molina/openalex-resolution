WITH direct AS (
 SELECT constraint_result AS reason,COUNT(*) AS cases FROM ar_e__R__ WHERE constraint_result!='eligible' GROUP BY 1
), jointly_blocked AS (
 SELECT x.classification AS reason,COUNT(*) AS cases FROM ar_x__R__ x GROUP BY 1
), totals AS (
 SELECT 'eligible_without_selected_root' AS reason,COUNTIF(r.a IS NULL) AS cases
 FROM ar_e__R__ e LEFT JOIN ar_r__R__ r ON r.a=e.a AND r.b=e.b WHERE e.constraint_result='eligible'
 UNION ALL
 SELECT 'joint_group_guard',COUNTIF(y.a IS NULL AND x.source IS NULL)
 FROM ar_r__R__ r LEFT JOIN ar_y__R__ y ON y.a=r.a AND y.b=r.b
 LEFT JOIN (SELECT DISTINCT source FROM ar_x__R__) x ON x.source=r.a
)
SELECT * FROM direct UNION ALL SELECT * FROM jointly_blocked UNION ALL SELECT * FROM totals
