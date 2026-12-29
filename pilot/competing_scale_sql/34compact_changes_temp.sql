CREATE TEMP TABLE broader_compact_work_changes AS
SELECT a.w,a.payload
FROM broader_compact_work_export a
LEFT JOIN `__OLD_COMPACT_WORKS__` p USING(w)
WHERE p.w IS NULL OR a.payload IS DISTINCT FROM p.payload
