SELECT h.id,h.ts,idx AS k,a.raw_name,a.raw_orcid,a.seed,s.affs,m.institutions
FROM history h JOIN byline b USING(id,ts)
CROSS JOIN UNNEST(b.authors) a WITH OFFSET idx
JOIN strings s ON s.id=h.id AND s.ts=h.ts AND s.k=idx
JOIN mappings m ON m.id=h.id AND m.ts=h.ts AND m.k=idx
WHERE h.ts!=h.latest AND h.n>100 AND h.id IN (SELECT id FROM focus)
ORDER BY h.id,h.ts,idx
