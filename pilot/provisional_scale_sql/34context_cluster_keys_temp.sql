CREATE TEMP TABLE context_cluster_keys AS
WITH candidates AS (
 SELECT m.*,membership_key,seed,affiliation_key,topic,collaborator_1,collaborator_2
 FROM context_clusters c CROSS JOIN UNNEST(c.members) m
 QUALIFY COUNT(*) OVER(PARTITION BY m.w,m.k)=1
), reconciled AS (
 SELECT *,FIRST_VALUE(STRUCT(w,k,ts)) OVER(PARTITION BY membership_key ORDER BY w,k) AS anchor,
          COUNT(*) OVER(PARTITION BY membership_key) AS n
 FROM candidates
)
SELECT w,k,ts,anchor,IF(seed=0,'provisional_distinctive_team','provisional_seed_affiliation_topic') AS reason_code,
       CAST(NULL AS STRING) AS evidence_account,NULLIF(seed,0) AS evidence_seed,affiliation_key,topic,collaborator_1,collaborator_2
FROM reconciled WHERE n>=2
