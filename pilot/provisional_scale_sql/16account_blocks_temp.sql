CREATE TEMP TABLE account_blocks AS
WITH name_keys AS (
 SELECT account,IF(full_name,block,NULL) AS name FROM inventory WHERE account IS NOT NULL
 UNION ALL
 SELECT account,name FROM profile_catalog CROSS JOIN UNNEST(names) name
 WHERE account IS NOT NULL AND name_count<=64
), counts AS (
 SELECT account,COUNT(DISTINCT name) AS n,
        ARRAY_AGG(DISTINCT name IGNORE NULLS ORDER BY name LIMIT 65) AS names
 FROM name_keys GROUP BY account
)
SELECT * FROM counts
