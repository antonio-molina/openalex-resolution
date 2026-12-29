CREATE TEMP TABLE broader_contest_export AS
SELECT w,k,y,seed,original_ref,TO_JSON_STRING(candidates) AS candidates
FROM broader_contests
