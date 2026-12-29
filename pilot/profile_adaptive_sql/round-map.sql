CREATE TEMP TABLE ar_m__R__ AS
SELECT m.source,COALESCE(r.b,m.target) AS target FROM ar_m__P__ m
LEFT JOIN ar_y__R__ r ON r.a=m.target
UNION ALL SELECT a,b FROM ar_y__R__
