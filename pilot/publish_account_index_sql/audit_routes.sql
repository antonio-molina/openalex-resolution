WITH expected AS (SELECT * FROM `__DRAFT_ROUTES__`),
actual AS (SELECT * FROM `__DEST__.account_merge_routes`),
diff AS (
 SELECT * FROM expected EXCEPT DISTINCT SELECT * FROM actual
), extra AS (
 SELECT * FROM actual EXCEPT DISTINCT SELECT * FROM expected
)
SELECT COUNT(*) AS routes,COUNT(DISTINCT source) AS sources,SUM(bylines) AS moved,
 (SELECT COUNT(*) FROM diff) AS missing,(SELECT COUNT(*) FROM extra) AS extra
FROM actual
