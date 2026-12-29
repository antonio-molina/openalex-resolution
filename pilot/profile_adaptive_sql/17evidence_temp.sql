CREATE TEMP TABLE ar_evidence AS
SELECT * FROM ar_native UNION ALL SELECT * FROM ar_borrowed
