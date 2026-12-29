WITH anchor AS (
 SELECT COUNTIF(state='grouped') AS indexed_established_profiles FROM os_profiles
), original_competition AS (
 SELECT w,k,ts, COUNT(DISTINCT target) AS options
 FROM os_checked WHERE constraint_result='eligible'
 GROUP BY w,k,ts HAVING options>1
), placements AS (
 SELECT COUNT(*) AS attachments,COUNT(DISTINCT a.target) AS receiving_profiles,
 COUNTIF(p.account IS NULL) AS attachments_without_orcid,
 COUNTIF(a.target!=a.witness_ref OR mf.target IS NOT NULL) AS attachments_to_merged_profiles,
 COUNTIF(o.options>1 AND q.survivors=1 AND mf.target IS NOT NULL) AS attachments_after_competing_targets_collapsed,
 COUNTIF(a.explanation IS NULL OR ARRAY_LENGTH(a.witnesses)=0) AS missing_explanations
 FROM os_attachments a JOIN os_core p ON p.w=a.w AND p.k=a.k AND p.ts=a.ts
 LEFT JOIN (SELECT DISTINCT target FROM os_merges) mf ON mf.target=a.target
 JOIN os_preferred q ON q.w=a.w AND q.k=a.k AND q.ts=a.ts
 LEFT JOIN original_competition o ON o.w=a.w AND o.k=a.k AND o.ts=a.ts
), merges AS (
 SELECT COUNT(*) AS merged_established_profiles,COUNT(DISTINCT target) AS merge_groups,
 SUM(p.n) AS established_bylines_moved,COUNTIF(explanation IS NULL OR ARRAY_LENGTH(witnesses)=0) AS missing_merge_explanations
 FROM os_merges r JOIN os_profiles p ON p.ref=r.source
), retrieval AS (
 SELECT COUNT(*) AS provisional_positions_retrieved,COUNT(DISTINCT source) AS provisional_profiles_retrieved
 FROM os_decisions
), pairing AS (
 SELECT COUNT(*) AS pairs,
 COUNTIF(decision IN ('common_effective_orcid','recurring_affiliation_and_related_topics',
                     'recurring_distinctive_collaborators_and_related_topics')) AS supported_pairs
 FROM os_merge_scores
), cohorts AS (
 SELECT COUNT(*) AS competing_source_profiles,COUNTIF(target_count>128) AS bounded_competing_source_profiles
 FROM os_cohorts
)
SELECT * FROM anchor CROSS JOIN placements CROSS JOIN merges CROSS JOIN retrieval CROSS JOIN pairing CROSS JOIN cohorts
