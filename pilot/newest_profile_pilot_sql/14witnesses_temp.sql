CREATE TEMP TABLE missed_pilot_witnesses AS
WITH candidate_keys AS (
 SELECT case_id,'account' AS kind,account AS key FROM missed_pilot_sample WHERE stratum='missed_orcid'
 UNION ALL SELECT case_id,'block',block FROM missed_pilot_sample WHERE stratum!='missed_orcid' AND block IS NOT NULL
 UNION ALL SELECT case_id,'seed',CAST(seed AS STRING) FROM missed_pilot_sample WHERE stratum!='missed_orcid' AND seed IS NOT NULL
), matched AS (
 SELECT c.profile_ref,c.w,c.k,c.seed,c.block,c.repeated,c.explicit_hold,c.account,c.ts
 FROM `__CORPUS__` c
 WHERE c.account IN (SELECT key FROM candidate_keys WHERE kind='account')
 OR c.block IN (SELECT key FROM candidate_keys WHERE kind='block')
 OR CAST(c.seed AS STRING) IN (SELECT key FROM candidate_keys WHERE kind='seed')
)
SELECT l.case_id,COALESCE(r.survivor,c.profile_ref) AS ref,l.kind,c.w,c.k,c.ts,c.block,c.repeated,c.explicit_hold,c.account
FROM matched c CROSS JOIN UNNEST([STRUCT('account' AS kind,c.account AS key),('block',c.block),('seed',CAST(c.seed AS STRING))]) probe
JOIN candidate_keys l ON l.kind=probe.kind AND l.key=probe.key
LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=c.profile_ref
