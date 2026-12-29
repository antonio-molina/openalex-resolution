SELECT w.id, w.updated_date ts,
 TO_HEX(SHA256(NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(w.title,NFKC),r'\s+',' ')),''))) title_token
FROM `singular-ally-404614.openalex_sept26.works_raw` w
JOIN (SELECT DISTINCT id,ts FROM focus) f ON f.id=w.id AND f.ts=w.updated_date
ORDER BY w.id
