CREATE TEMP TABLE hold_current AS
SELECT e.*,n.names[SAFE_OFFSET(e.k)] AS raw_name,s.y,s.doi,
 n.w IS NOT NULL AND e.k>=0 AND e.k<ARRAY_LENGTH(n.names) AND s.w IS NOT NULL AS exact_key
FROM hold_evidence_keys e
LEFT JOIN `__NAMES__` n USING(w) LEFT JOIN `__SCOPE__` s USING(w,ts)
