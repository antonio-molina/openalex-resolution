WITH catalog AS (
 SELECT id,ANY_VALUE(display_name) label,ANY_VALUE(ror) ror,ANY_VALUE(country_code) country
 FROM `singular-ally-404614.openalex_sept26.institutions_raw` GROUP BY id HAVING COUNT(*)=1
), expanded AS (
 SELECT m.id,m.ts,k,ARRAY_AGG(STRUCT(i.id,label,ror,country) ORDER BY j) institutions
 FROM mappings m CROSS JOIN UNNEST(m.institutions) i WITH OFFSET j LEFT JOIN catalog c ON c.id=i.id
 GROUP BY m.id,m.ts,k
)
SELECT s.id,s.ts,s.k,s.affs,e.institutions
FROM strings s LEFT JOIN expanded e USING(id,ts,k)
WHERE EXISTS (SELECT 1 FROM focus f WHERE f.id=s.id AND f.ts=s.ts AND f.k=s.k)
 OR EXISTS (SELECT 1 FROM history h WHERE h.id=s.id AND h.ts=s.ts AND h.ts!=h.latest AND h.n<=100)
ORDER BY s.id,s.ts,s.k
