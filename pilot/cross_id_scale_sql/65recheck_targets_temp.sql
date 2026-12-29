CREATE TEMP TABLE xid_recheck_targets AS
SELECT e.w,e.k,e.payload FROM (__EVIDENCE_UNION__) e
JOIN (SELECT DISTINCT w,k FROM (__RECHECK_UNION__)) r USING(w,k)
WHERE e.target
