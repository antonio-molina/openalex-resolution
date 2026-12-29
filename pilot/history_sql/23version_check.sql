WITH keys AS (SELECT DISTINCT id FROM account_positions WHERE copies=2)
SELECT COUNT(*) expected, COUNTIF(k.id IS NULL OR a.copies IS DISTINCT FROM 2 OR i.copies IS DISTINCT FROM 2) errors
FROM keys k FULL JOIN version_aff a USING(id) FULL JOIN version_inst i USING(id)
