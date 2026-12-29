CREATE TEMP TABLE os_merge_scores AS
WITH proofs AS (
 __MERGE_PROOF_UNION__
), grouped AS (
 SELECT a,b,LOGICAL_OR(account_witness) AS account_witness,
 ARRAY_CONCAT_AGG(left_aff) AS l_aff,ARRAY_CONCAT_AGG(right_aff) AS r_aff,
 ARRAY_CONCAT_AGG(left_team) AS l_team,ARRAY_CONCAT_AGG(right_team) AS r_team,
 ARRAY_CONCAT_AGG(proof LIMIT 16) AS proofs
 FROM proofs GROUP BY a,b
), rated AS (
 SELECT a,b,account_witness,
 LEAST((SELECT COUNT(DISTINCT x) FROM UNNEST(l_aff) x),(SELECT COUNT(DISTINCT x) FROM UNNEST(r_aff) x)) AS recurring_aff,
 LEAST((SELECT COUNT(DISTINCT x) FROM UNNEST(l_team) x),(SELECT COUNT(DISTINCT x) FROM UNNEST(r_team) x)) AS recurring_team,
 ARRAY(SELECT AS STRUCT kind,l,h,common_topic FROM UNNEST(proofs)
       ORDER BY (kind=1) DESC,common_topic DESC,l.w DESC,h.w DESC LIMIT 4) AS witnesses
 FROM grouped
)
SELECT g.*,r.witnesses,IFNULL(r.recurring_aff,0) AS recurring_aff,IFNULL(r.recurring_team,0) AS recurring_team,
 CASE WHEN g.guard!='eligible' THEN g.guard
  WHEN r.account_witness THEN 'common_effective_orcid'
  WHEN r.recurring_aff>=2 THEN 'recurring_affiliation_and_related_topics'
  WHEN r.recurring_team>=2 THEN 'recurring_distinctive_collaborators_and_related_topics'
  ELSE 'insufficient_direct_profile_evidence' END AS decision
FROM os_merge_guards g LEFT JOIN rated r USING(a,b)
