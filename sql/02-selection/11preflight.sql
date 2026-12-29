SELECT COUNT(*) ids, SUM(copies) versions_n,COUNTIF(copies=2) pairs_n,
 COUNTIF(first_ok OR last_ok) direct,COUNTIF(copies=2 AND (first_ok OR last_ok)) direct_pairs,
 COUNTIF(copies NOT IN (1,2) OR id IS NULL OR first_v.ts IS NULL OR last_v.ts IS NULL
 OR (copies=2 AND first_v.ts>=last_v.ts)) invalid
FROM ordered_raw
