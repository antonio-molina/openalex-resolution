CREATE TEMP TABLE broader_history AS
SELECT w,FALSE AS historical_sensitive,FALSE AS version_guard,TRUE AS exact_current
FROM broader_bylines
