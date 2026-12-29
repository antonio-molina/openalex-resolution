CREATE TEMP TABLE lm_available AS
SELECT b.source,ARRAY_AGG(p ORDER BY preference) AS choices
FROM lm_best b CROSS JOIN UNNEST(b.choices) p WITH OFFSET preference
LEFT JOIN lm_edge_conflicts v ON v.source=b.source AND v.target=p.target
WHERE v.source IS NULL
GROUP BY b.source
