CREATE TEMP TABLE os_account_edges AS
WITH queries AS (
 SELECT q.w,q.k,q.ts,q.ref AS source,q.block,q.paper,q.account,a.profiles,a.aliases
 FROM os_core q JOIN os_account_sizes a USING(account)
 WHERE q.state='provisional' AND q.block IS NOT NULL
), witnesses AS (
 SELECT q.w,q.k,q.ts,q.source,a.ref AS target,p
 FROM queries q JOIN os_account_aliases a USING(account) CROSS JOIN UNNEST(a.witnesses) p
 WHERE q.profiles<=12 AND q.aliases<=128 AND q.w!=p.w AND q.paper!=p.paper
 AND CASE WHEN q.block=a.block AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(q.block,r'[\p{L}]{2,}'))>=2
      THEN TRUE ELSE likely_name_guard(TO_JSON_STRING(STRUCT([q.block] AS a,[a.block] AS b)))='compatible' END
), edges AS (
 SELECT w,k,ts,source,target,TRUE AS same_account,FALSE AS seed_context,FALSE AS aff_context,
 FALSE AS same_topic,ARRAY<INT64>[] AS aff_papers,ARRAY<INT64>[] AS team_papers,ARRAY<INT64>[] AS context_papers,
 ARRAY_AGG(STRUCT(p.w,p.k,p.ts,TRUE AS account_hit,FALSE AS seed_hit,FALSE AS aff_hit,FALSE AS team_hit,
    FALSE AS nearby_aff,FALSE AS same_topic) ORDER BY p.w DESC,p.k LIMIT 3) AS evidence,
 FALSE AS broad_account,FALSE AS broad_context
 FROM witnesses GROUP BY w,k,ts,source,target
)
SELECT * FROM edges
UNION ALL SELECT w,k,ts,source,CAST(NULL AS STRING),FALSE,FALSE,FALSE,FALSE,
 ARRAY<INT64>[],ARRAY<INT64>[],ARRAY<INT64>[],
 ARRAY<STRUCT<w INT64,k INT64,ts TIMESTAMP,account_hit BOOL,seed_hit BOOL,aff_hit BOOL,team_hit BOOL,nearby_aff BOOL,same_topic BOOL>>[],
 TRUE,FALSE FROM queries WHERE profiles>12 OR aliases>128
