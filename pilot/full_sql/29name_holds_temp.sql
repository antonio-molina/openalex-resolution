CREATE TEMP TABLE name_account_holds AS
SELECT block,COUNT(*) positions,COUNT(DISTINCT compact) accounts,COUNT(DISTINCT id) works,
 COUNT(DISTINCT seed) seeds
FROM account_positions WHERE block IS NOT NULL
GROUP BY block HAVING COUNT(DISTINCT compact)>1
