CREATE TEMP TABLE lm_claims
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 8, 1)) AS
WITH hits AS (
 SELECT * EXCEPT(shard) FROM lm_base_hits
 UNION ALL SELECT * EXCEPT(shard) FROM lm_team_hits
 UNION ALL SELECT * EXCEPT(shard) FROM lm_aff_hits0
 UNION ALL SELECT * EXCEPT(shard) FROM lm_aff_hits1
 UNION ALL SELECT * EXCEPT(shard) FROM lm_aff_hits2
 UNION ALL SELECT * EXCEPT(shard) FROM lm_aff_hits3
), aggregated AS (
SELECT source,target,FARM_FINGERPRINT(source) & 7 AS shard,ANY_VALUE(target_n) AS target_n,ANY_VALUE(target_state) AS target_state,
 LOGICAL_OR(kind='orcid') AS same_account,
 LOGICAL_OR(l.seed=r.seed AND l.seed>0) AS same_id,
 LOGICAL_OR(kind IN ('seed_team','context_team')) AS team,
 LOGICAL_OR(kind IN ('seed_aff','context_aff','context_aff_field')) AS aff,
 LOGICAL_OR(kind='context_aff_field') AS aff_subfield,
 MAX(members) AS broadest_posting,
 ARRAY_AGG(STRUCT(kind,signal,l,r,members) ORDER BY
  CASE kind WHEN 'orcid' THEN 5 WHEN 'seed_team' THEN 4 WHEN 'context_team' THEN 4
   WHEN 'context_aff_field' THEN 3 WHEN 'seed_aff' THEN 3 WHEN 'context_aff' THEN 3 ELSE 1 END DESC,
  l.block=r.block DESC,l.w DESC,r.w DESC,kind LIMIT 4) AS proof
FROM hits GROUP BY source,target
)
SELECT * FROM aggregated
QUALIFY ROW_NUMBER() OVER(PARTITION BY source ORDER BY
 12*CAST(same_account AS INT64)+4*CAST(same_id AS INT64)
 +3*CAST(team AS INT64)+2*CAST(aff AS INT64) DESC,target_n DESC,target)<=12
