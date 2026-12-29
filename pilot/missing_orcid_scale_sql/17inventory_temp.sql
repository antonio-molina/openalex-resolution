CREATE TEMP TABLE m_inventory AS
WITH repeated AS (
 SELECT w,block FROM rule_positions WHERE block IS NOT NULL GROUP BY w,block HAVING COUNT(*)>1
), holds AS (
 SELECT DISTINCT work_id,source_updated_at,author_offset
 FROM `singular-ally-404614.openalex_resolution_sept26_orcid_2014_2026_v1.multiple_orcid_holds`
), source AS (
 SELECT p.w,p.k,p.y,p.n,p.block,p.seed,p.compact,s.ts,
        NULLIF(REGEXP_REPLACE(LOWER(TRIM(s.doi)),r'^https?://(dx\.)?doi\.org/',''),'') AS doi,
        a.profile_ref,a.profile_state,q.compact AS valid_account,a.reason_code,
        CASE WHEN s.sensitive OR h.work_id IS NOT NULL OR d.w IS NOT NULL THEN 'protected'
             WHEN p.block IS NULL OR ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))<2
               OR REGEXP_CONTAINS(p.block,r'(^|[^\p{L}\p{N}_])(consortium|committee|collaboration|study group|investigators|task force|network|working group)([^\p{L}\p{N}_]|$)')
               THEN 'incomplete_name'
             WHEN p.n>30 THEN 'large_team'
             ELSE 'eligible' END AS guard
 FROM rule_positions p JOIN work_scope s USING(w)
 JOIN `singular-ally-404614.openalex_resolution_sept26_orcid_2014_2026_v1.authorship_assignments` a
   ON a.work_id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING))
   AND a.source_updated_at=s.ts AND a.author_offset=p.k
 LEFT JOIN rule_accounts q USING(compact)
 LEFT JOIN holds h ON h.work_id=a.work_id AND h.source_updated_at=s.ts AND h.author_offset=p.k
 LEFT JOIN repeated d ON d.w=p.w AND d.block=p.block
 WHERE a.profile_state IN ('unresolved','grouped')
)
SELECT *,CASE WHEN profile_state='unresolved' AND valid_account IS NULL THEN 'target'
             WHEN profile_state='grouped' AND valid_account IS NOT NULL THEN 'anchor' END AS role,
       CASE WHEN compact IS NOT NULL AND valid_account IS NULL THEN 'invalid_reported_orcid'
            ELSE guard END AS gate
FROM source
WHERE (profile_state='unresolved' AND valid_account IS NULL)
   OR (profile_state='grouped' AND valid_account IS NOT NULL AND guard='eligible')
