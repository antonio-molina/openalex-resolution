CREATE TEMP TABLE os_decisions AS
WITH searched AS (
 SELECT w,k,ts,ANY_VALUE(source) AS source,LOGICAL_OR(target IS NULL) AS bounded,
 COUNTIF(target IS NOT NULL AND constraint_result='eligible') AS eligible_edges,
 COUNTIF(target IS NOT NULL) AS retrieved_candidates,
 ARRAY_AGG(STRUCT(target,constraint_result,score,rule,witnesses)
   ORDER BY (constraint_result='eligible') DESC,(target IS NOT NULL) DESC,score DESC,target LIMIT 1)[OFFSET(0)] AS example
 FROM os_checked GROUP BY w,k,ts
)
SELECT s.*,p.best,p.runner,a.target AS attached_target,
 CASE WHEN a.w IS NOT NULL THEN 'profile_addition'
  WHEN p.outcome='remaining_competing_established_profiles' THEN p.outcome
  WHEN guard.paper_result!='eligible' THEN guard.paper_result
  WHEN sep.source IS NOT NULL THEN 'verified_incoming_separation'
  WHEN j.target IS NOT NULL THEN 'joint_effective_orcid_conflict'
  WHEN n.target IS NOT NULL AND guard.rule!='same_effective_orcid' THEN 'joint_name_conflict_or_bound'
  WHEN guard.target IS NOT NULL THEN 'retained_reference_after_split'
  WHEN s.eligible_edges>0 AND s.bounded THEN 'bounded_posting'
  WHEN s.eligible_edges>0 THEN 'merged_target_or_separation_guard'
  ELSE s.example.constraint_result END AS outcome
FROM searched s LEFT JOIN os_preferred p USING(w,k,ts,source)
LEFT JOIN os_attachments a USING(w,k,ts,source)
LEFT JOIN os_byline_paper_checks guard USING(w,k,ts,source)
LEFT JOIN os_attachment_separation sep ON sep.source=s.source AND sep.target=guard.target
LEFT JOIN os_joint_accounts j ON j.target=guard.target LEFT JOIN os_joint_names n ON n.target=guard.target
