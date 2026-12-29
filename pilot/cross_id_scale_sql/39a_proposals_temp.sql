CREATE TEMP TABLE xid_proposals AS
SELECT d.w,d.k,h.ts,h.year,h.doi,h.title_key,p.ref AS previous_ref,d.best.ref AS profile_ref,
 d.reason,d.best.points AS points,d.runner_up_bound AS runner_up,d.bound_used,d.best.publications,d.best.components,
 d.best.proof,d.candidates,d.plausible
FROM (__DECISION_UNION__) d JOIN xid_positions p USING(w,k)
JOIN xid_headers h USING(w)
WHERE d.reason IN ('recurring_distinctive_coauthor','corroborating_institution_history',
                   'coauthor_and_institution_on_separate_papers')
