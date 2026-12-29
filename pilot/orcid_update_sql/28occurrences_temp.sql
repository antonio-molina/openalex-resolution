CREATE TEMP TABLE update_occurrences AS
WITH repeated AS (
 SELECT w,block FROM rule_positions WHERE block IS NOT NULL GROUP BY w,block HAVING COUNT(*)>1
), protected_positions AS (
 SELECT DISTINCT SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS w,
                 source_updated_at AS ts,author_offset AS k
 FROM `singular-ally-404614.openalex_resolution_sept26_replay_2014_2026_v1.multiple_orcid_holds`
)
SELECT p.w,p.k,p.y,s.ts,p.block,p.code,p.profile,a.compact AS account,
 IFNULL(h.w IS NOT NULL OR p.code IN ('C','T','Y'),FALSE) AS identity_hold,
 CASE WHEN p.code NOT IN ('U','N','S') THEN 'published_assignment_or_hold'
      WHEN h.w IS NOT NULL THEN 'explicit_identity_hold'
      WHEN s.sensitive THEN 'sensitive_work'
      WHEN d.w IS NOT NULL THEN 'duplicate_name_on_work'
      WHEN p.block IS NULL OR ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))<2
        OR REGEXP_CONTAINS(p.block,r'(^|[^\p{L}\p{N}_])(consortium|committee|collaboration|study group|investigators|task force|network|working group)([^\p{L}\p{N}_]|$)')
        THEN 'incomplete_or_group_name'
      ELSE 'eligible_occurrence' END AS status
FROM rule_positions p
JOIN rule_accounts a USING(compact)
JOIN work_scope s USING(w)
LEFT JOIN repeated d ON d.w=p.w AND d.block=p.block
LEFT JOIN protected_positions h ON h.w=p.w AND h.k=p.k AND h.ts=s.ts
