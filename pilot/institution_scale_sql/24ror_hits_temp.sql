CREATE TEMP TABLE ror_catalog AS
SELECT ror,ARRAY_AGG(DISTINCT id ORDER BY id) AS ids
FROM institution_catalog WHERE ror IS NOT NULL GROUP BY ror
