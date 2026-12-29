CREATE TEMP TABLE ar_retrieval AS
WITH placed AS (
 SELECT w,k,ts,ref,state,account,block,paper FROM ar_base
), bounds AS (
 SELECT w,k,ts,LOGICAL_OR(broad_account) AS account_bound,LOGICAL_OR(broad_context) AS context_bound
 FROM os_checked WHERE target IS NULL GROUP BY w,k,ts
), exact AS (
 SELECT p.w,p.k,p.ts,p.ref AS source,h.ref AS target,p.account AS source_account,h.account AS witness_account,
   old.rule,wh AS witness,h.paper AS witness_paper
 FROM os_checked old JOIN placed p ON p.w=old.w AND p.k=old.k AND p.ts=old.ts AND p.state='provisional'
 CROSS JOIN UNNEST(old.witnesses) wh
 JOIN placed h ON h.w=wh.w AND h.k=wh.k AND h.ts=wh.ts AND h.ref!=p.ref AND h.state='grouped'
 WHERE old.constraint_result IN ('eligible','incompatible_or_unconfirmed_history_names','name_history_bound',
    'conflicting_effective_orcids','repeated_paper_in_target_history') AND p.paper!=h.paper AND p.w!=h.w
), dedup AS (
 SELECT w,k,ts,source,target,source_account,witness_account,witness_paper,witness.w AS peer_w,
  witness.k AS peer_k,witness.ts AS peer_ts,
  LOGICAL_OR(rule='same_effective_orcid' AND witness.account_hit) AS shared_account,
  LOGICAL_OR(witness.seed_hit) AS shared_seed,LOGICAL_OR(witness.aff_hit) AS shared_aff,
  LOGICAL_OR(witness.team_hit) AS shared_team,LOGICAL_OR(witness.nearby_aff) AS nearby_aff,
  LOGICAL_OR(witness.same_topic) AS same_topic
 FROM exact GROUP BY w,k,ts,source,target,source_account,witness_account,witness_paper,peer_w,peer_k,peer_ts
), grouped AS (
 SELECT w,k,ts,source,target,ANY_VALUE(source_account) AS account,
 COUNT(DISTINCT IF(shared_aff,witness_paper,NULL)) AS affiliation_papers,
 COUNT(DISTINCT IF(shared_team,witness_paper,NULL)) AS coauthor_papers,
 COUNT(DISTINCT IF(shared_aff OR shared_team,witness_paper,NULL)) AS context_papers,
 LOGICAL_OR(shared_account AND IFNULL(source_account=witness_account,FALSE)) AS account_hit,
 LOGICAL_OR(shared_seed AND (shared_aff OR shared_team)) AS seed_hit,
 LOGICAL_OR(nearby_aff) AS nearby_aff,
 LOGICAL_OR(shared_aff AND shared_team AND (nearby_aff OR same_topic)) AS corroborated_single,
 ARRAY_AGG(STRUCT(peer_w AS w,peer_k AS k,peer_ts AS ts,shared_account AS account_hit,
                  shared_seed AS seed_hit,shared_aff AS aff_hit,shared_team AS team_hit,nearby_aff,same_topic)
   ORDER BY shared_account DESC,shared_seed DESC,shared_team DESC,same_topic DESC,peer_w DESC,peer_k LIMIT 4) AS witnesses
 FROM dedup GROUP BY w,k,ts,source,target
)
SELECT g.*,CASE WHEN account_hit THEN 'same_effective_orcid' WHEN seed_hit THEN 'openalex_id_with_context'
 ELSE 'cross_id_context' END AS rule,
 CASE WHEN account_hit THEN 100 WHEN seed_hit THEN 72 ELSE 58 END
 +LEAST(3,coauthor_papers)*3+LEAST(3,affiliation_papers)*2+LEAST(2,context_papers) AS score
FROM grouped g LEFT JOIN bounds b USING(w,k,ts)
WHERE (account_hit OR seed_hit OR corroborated_single OR
   (context_papers>=2 AND (coauthor_papers>=1 OR (affiliation_papers>=2 AND nearby_aff))))
AND NOT IFNULL(b.account_bound,FALSE)
AND (NOT IFNULL(b.context_bound,FALSE) OR account_hit OR coauthor_papers>=2)
