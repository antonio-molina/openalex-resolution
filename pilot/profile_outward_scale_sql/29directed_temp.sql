CREATE TEMP TABLE os_directed AS
WITH accepted AS (
 SELECT *, CASE WHEN (left_account IS NOT NULL AND right_account IS NULL)
                 OR ((left_account IS NULL)=(right_account IS NULL) AND left_bylines>=right_bylines) THEN a ELSE b END AS target
 FROM os_merge_scores
 WHERE decision IN ('common_effective_orcid','recurring_affiliation_and_related_topics','recurring_distinctive_collaborators_and_related_topics')
)
SELECT IF(target=a,b,a) AS source,target,decision,a,b,recurring_aff,recurring_team,witnesses,
 IF(target=a,left_bylines,right_bylines) AS target_size,
 IF(target=a,left_account,right_account) AS account
FROM accepted
