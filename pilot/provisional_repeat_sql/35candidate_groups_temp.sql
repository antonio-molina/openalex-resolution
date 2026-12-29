CREATE TEMP TABLE candidate_groups AS
WITH account_groups AS (
 SELECT evidence_account,ARRAY_AGG(STRUCT(w,k,ts) ORDER BY w,k) AS members
 FROM orcid_cluster_keys GROUP BY evidence_account
)
SELECT membership_key,members,IF(seed=0,'provisional_distinctive_team','provisional_seed_affiliation_topic') AS reason_code,
       CAST(NULL AS STRING) AS account,NULLIF(seed,0) AS seed,affiliation_key,topic,collaborator_1,collaborator_2
FROM context_clusters
UNION ALL
SELECT SHA256(TO_JSON_STRING(members)),members,'provisional_same_orcid_name',evidence_account,NULL,NULL,NULL,NULL,NULL
FROM account_groups
