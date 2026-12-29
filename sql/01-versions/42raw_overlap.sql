WITH p AS (SELECT id,COUNT(*) n FROM projected GROUP BY id)
SELECT copies,first_ok,last_ok,n,COUNT(*) ids,
 COUNTIF(first_ok AND x.id IS NULL) missing_first_direct,COUNTIF(last_ok AND y.id IS NULL) missing_last_direct,
 COUNTIF(x.id IS NULL AND y.id IS NULL) neither_matches
FROM ordered_raw r LEFT JOIN p USING(id)
LEFT JOIN projected x ON x.id=r.id AND x.ts=r.first_v.ts
LEFT JOIN projected y ON y.id=r.id AND y.ts=r.last_v.ts
GROUP BY copies,first_ok,last_ok,n ORDER BY ids DESC
