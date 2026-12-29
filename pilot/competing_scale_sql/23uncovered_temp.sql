CREATE TEMP TABLE broader_uncovered AS
SELECT t.w,t.ts FROM broader_work_keys t LEFT JOIN `__HISTORY__` h USING(w)
WHERE h.w IS NULL
