CREATE TEMP TABLE hold_name_verdicts AS
SELECT profile_ref,
 CASE
   WHEN forms>64 THEN STRUCT('search_limit' AS state,0.0 AS a,0.0 AS b,ARRAY<STRING>[] AS operations)
   -- The ASCII self-comparison is exact when at least two alphabetic tokens are full.
   WHEN forms=1 AND REGEXP_CONTAINS(JSON_VALUE(items[OFFSET(0)].payload,'$[1]'),r'^[a-z ]+$')
     AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(JSON_VALUE(items[OFFSET(0)].payload,'$[1]'),r'[a-z]{2,}'))>=2
   THEN STRUCT('compatible' AS state,0.0 AS a,0.0 AS b,ARRAY<STRING>[] AS operations)
   ELSE hold_name_compatibility(ARRAY(
     SELECT i.payload FROM UNNEST(items) i WITH OFFSET offset_number ORDER BY offset_number))
 END AS verdict
FROM hold_name_forms
