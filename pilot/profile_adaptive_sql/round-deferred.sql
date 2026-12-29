CREATE TEMP TABLE ar_d__R__ AS
SELECT r.a AS source,r.b AS target
FROM ar_r__R__ r LEFT JOIN ar_y__R__ a ON a.a=r.a AND a.b=r.b
WHERE a.a IS NULL
