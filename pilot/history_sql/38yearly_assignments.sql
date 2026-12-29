WITH by_year AS (
 SELECT EXTRACT(YEAR FROM h.pub) AS year,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'P',''))) AS code_p,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'W',''))) AS code_w,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'X',''))) AS code_x,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'S',''))) AS code_s,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'N',''))) AS code_n,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'U',''))) AS code_u,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'I',''))) AS code_i,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'T',''))) AS code_t,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'G',''))) AS code_g,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'C',''))) AS code_c,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'R',''))) AS code_r,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'D',''))) AS code_d,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'V',''))) AS code_v,
 SUM(LENGTH(r.dispositions)-LENGTH(REPLACE(r.dispositions,'Y',''))) AS code_y
 FROM review_export r JOIN history h ON r.id=h.id AND h.ts=h.latest AND h.eligible
 GROUP BY year
)
SELECT year,x.code,x.occurrences
FROM by_year CROSS JOIN UNNEST([
 STRUCT('P' AS code, code_p AS occurrences),
 STRUCT('W' AS code, code_w AS occurrences),
 STRUCT('X' AS code, code_x AS occurrences),
 STRUCT('S' AS code, code_s AS occurrences),
 STRUCT('N' AS code, code_n AS occurrences),
 STRUCT('U' AS code, code_u AS occurrences),
 STRUCT('I' AS code, code_i AS occurrences),
 STRUCT('T' AS code, code_t AS occurrences),
 STRUCT('G' AS code, code_g AS occurrences),
 STRUCT('C' AS code, code_c AS occurrences),
 STRUCT('R' AS code, code_r AS occurrences),
 STRUCT('D' AS code, code_d AS occurrences),
 STRUCT('V' AS code, code_v AS occurrences),
 STRUCT('Y' AS code, code_y AS occurrences)
]) x
ORDER BY year,code
