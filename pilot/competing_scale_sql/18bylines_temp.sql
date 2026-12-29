CREATE TEMP TABLE broader_bylines AS
SELECT t.w,t.ts,s.doi,s.sensitive,s.y,r.authors
FROM broader_work_keys t JOIN `__WORK_SCOPE__` s USING(w,ts)
JOIN `__RAW_CORE__` r USING(w)
