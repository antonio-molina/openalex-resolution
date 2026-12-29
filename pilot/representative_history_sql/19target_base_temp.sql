CREATE TEMP TABLE target_base AS
WITH cases AS (
 SELECT DISTINCT SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS w,
  source_updated_at AS ts,author_offset AS k
 FROM `singular-ally-404614.openalex_resolution_sept26_replay_2014_2026_v1.multiple_orcid_holds`
), repeated AS (
 SELECT w,block FROM rule_positions WHERE block IS NOT NULL AND w IN (SELECT w FROM representative_sample)
 GROUP BY w,block HAVING COUNT(*)>1
)
SELECT p.w,p.y,p.n,p.k,p.block,p.seed,p.code,a.compact AS account,
 ARRAY(SELECT DISTINCT ref FROM UNNEST(ARRAY_CONCAT(IFNULL(o.refs,[]),IFNULL(n.refs,[]),IFNULL(s.refs,[]))) ref
       ORDER BY ref LIMIT 25) AS refs,
 IFNULL(o.total,0) AS account_total,IFNULL(s.total,0) AS seed_total,IFNULL(n.total,0) AS name_total,
 IFNULL(s.refs,[]) AS seed_refs,
 w.sensitive OR c.w IS NOT NULL OR d.w IS NOT NULL
 OR (p.compact IS NOT NULL AND a.compact IS NULL)
 OR IFNULL(a.protected>0 OR a.works<a.positions,FALSE) AS guard,
 IFNULL(a.distinct_names=1 AND a.unnamed=0,FALSE) AS account_context_complete
FROM rule_positions p
JOIN representative_sample sampled ON sampled.w=p.w AND sampled.k=p.k AND sampled.lifecycle='unresolved'
JOIN work_scope w ON p.w=w.w
LEFT JOIN cases c ON p.w=c.w AND p.k=c.k AND w.ts=c.ts
LEFT JOIN repeated d ON p.w=d.w AND p.block=d.block
LEFT JOIN rule_accounts a ON p.compact=a.compact
LEFT JOIN rule_lookup o ON o.kind='account' AND o.lookup_key=a.compact
LEFT JOIN rule_lookup n ON n.kind='name' AND n.lookup_key=p.block
LEFT JOIN rule_lookup s ON s.kind='seed' AND s.lookup_key=CAST(p.seed AS STRING) AND a.compact IS NULL AND p.seed!=0
WHERE p.code IN ('U','N','S')
