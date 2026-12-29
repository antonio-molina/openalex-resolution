CREATE TEMP TABLE broader_contests AS
SELECT w,k,ANY_VALUE(ts) AS ts,ANY_VALUE(y) AS y,ANY_VALUE(seed) AS seed,
       ANY_VALUE(previous_profile_ref) AS original_ref,
       ARRAY_AGG(STRUCT(profile_ref,witness) ORDER BY profile_ref) AS candidates
FROM `__HITS__` GROUP BY w,k HAVING COUNT(*)>1
