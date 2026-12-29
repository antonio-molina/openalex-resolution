CREATE TEMP TABLE xid_recheck_scores AS
SELECT r.w,r.k,r.ref,p.held,p.established,p.conflicting_accounts,
 xhistory_score(t.payload,h.payload) AS score
FROM (__RECHECK_UNION__) r JOIN xid_recheck_targets t USING(w,k)
JOIN xid_recheck_history h USING(ref) JOIN xid_profiles p USING(ref)
