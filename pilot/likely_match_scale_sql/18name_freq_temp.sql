CREATE TEMP TABLE lm_name_freq AS
SELECT block,COUNT(DISTINCT ref) AS profiles
FROM lm_positions WHERE block IS NOT NULL GROUP BY block
