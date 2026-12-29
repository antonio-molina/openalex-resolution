WITH decisions AS (SELECT w,k,reason FROM (__DECISION_UNION__)),
 expected AS (SELECT p.w,p.k FROM xid_positions p WHERE p.pending),
 results AS (SELECT w,k FROM decisions WHERE reason!='context_frame_bound')
SELECT
 (SELECT COUNT(*) FROM expected) AS eligible_pending,
 (SELECT COUNT(*) FROM decisions) AS gated,
 (SELECT COUNT(*) FROM (SELECT DISTINCT w,k FROM decisions)) AS unique_decisions,
 (SELECT COUNT(*) FROM decisions d LEFT JOIN expected p USING(w,k) WHERE p.w IS NULL) AS outside_pending,
 (SELECT COUNT(*) FROM results) AS past_context_cap,
 (SELECT COUNT(*) FROM xid_headers) AS work_headers,
 (SELECT COUNT(DISTINCT w) FROM xid_headers) AS unique_works
