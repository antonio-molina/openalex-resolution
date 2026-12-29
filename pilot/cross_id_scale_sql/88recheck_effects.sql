WITH old AS (SELECT w,k,reason,best.ref AS winner FROM (__DECISION_UNION__))
SELECT COUNT(*) AS rechecked_bylines,
 COUNTIF(r.reason IS DISTINCT FROM o.reason OR r.best.ref IS DISTINCT FROM o.winner) AS changed_ranked_outcome,
 COUNTIF(d.w IS NOT NULL AND NOT d.batch_collision AND (f.w IS NULL OR f.batch_collision)) AS preliminary_attachments_deferred,
 COUNTIF(f.w IS NOT NULL AND NOT f.batch_collision AND (d.w IS NULL OR d.batch_collision)) AS newly_supported,
 COUNTIF(d.w IS NOT NULL AND f.w IS NOT NULL AND NOT d.batch_collision AND NOT f.batch_collision
   AND d.profile_ref!=f.profile_ref) AS changed_recipient
FROM xid_recheck_decisions r JOIN old o USING(w,k)
LEFT JOIN xid_draft d USING(w,k) LEFT JOIN xid_final_draft f USING(w,k)
