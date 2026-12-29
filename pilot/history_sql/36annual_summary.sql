SELECT EXTRACT(YEAR FROM h.pub) AS year,COUNT(*) AS works,SUM(h.n) AS positions,
 COUNTIF(h.n=0) AS empty_works
FROM history h WHERE h.ts=h.latest AND h.eligible
GROUP BY year ORDER BY year
