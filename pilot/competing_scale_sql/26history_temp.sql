CREATE TEMP TABLE broader_history AS
SELECT t.w,h.sensitive AS historical_sensitive,g.w IS NOT NULL AS version_guard,TRUE AS exact_current
FROM broader_work_keys t JOIN `__HISTORY__` h USING(w) LEFT JOIN `__VERSION_GUARDS__` g USING(w)
UNION ALL
SELECT h.w,h.historical_sensitive,h.version_guard OR a.version_guard,h.exact_current
FROM broader_extra_history h JOIN broader_extra_aff a USING(w)
