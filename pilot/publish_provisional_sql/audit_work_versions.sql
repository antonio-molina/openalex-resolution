WITH unique_keys AS (
 SELECT work_id,COUNT(*) AS n FROM `__DEST__.work_versions` GROUP BY work_id
)
SELECT COUNT(*) AS works,SUM(n) AS versions,COUNTIF(n!=1) AS duplicate_work_ids,
       (SELECT COUNT(*) FROM `__DEST__.journal_priority_works`) AS additional_works,
       (SELECT SUM(authors_count) FROM `__DEST__.journal_priority_works`) AS additional_bylines
FROM unique_keys
