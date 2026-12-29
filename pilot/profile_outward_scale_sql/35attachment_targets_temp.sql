CREATE TEMP TABLE os_attachment_targets AS
SELECT source,ANY_VALUE(best.survivor) AS target,COUNT(DISTINCT best.survivor) AS targets
FROM os_preferred WHERE outcome='eligible'
GROUP BY source
