CREATE TEMP TABLE p2_inventory AS
WITH repeated AS (
 SELECT w,block FROM __RULE_POSITIONS__ WHERE block IS NOT NULL GROUP BY w,block HAVING COUNT(*)>1
), holds AS (
 SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__RELEASE__.multiple_orcid_holds`
), held_profiles AS (
 SELECT profile_ref FROM `__RELEASE__.group_profiles`
 WHERE profile_state IN ('held','grouped_on_hold')
 OR replay_review_state IN ('held','hold_pending_indexed_doi_review')
)
SELECT p.w,p.k,p.y,p.seed,p.block,a.profile_ref,a.profile_state,s.ts,
 NULLIF(REGEXP_REPLACE(LOWER(TRIM(s.doi)),r'^https?://(dx\.)?doi\.org/',''),'') AS doi,
 CASE WHEN s.sensitive OR h.work_id IS NOT NULL OR d.w IS NOT NULL OR g.profile_ref IS NOT NULL
           OR a.profile_state='grouped_on_hold' OR a.reason_code='context_protected_attribution' THEN 'protected'
      WHEN p.w=__DECLINED_WORK__ AND p.k=__DECLINED_OFFSET__
           AND s.ts=TIMESTAMP('__DECLINED_TIMESTAMP__') THEN 'prior_decline'
      WHEN a.profile_state='unresolved' AND NOT STARTS_WITH(a.reason_code,'context_') THEN 'outside_missing_orcid_rule'
      WHEN p.seed=0 THEN 'missing_openalex_id'
      WHEN p.block IS NULL OR ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))<2
        OR REGEXP_CONTAINS(p.block,r'(^|[^\p{L}\p{N}_])(consortium|committee|collaboration|study group|investigators|task force|network|working group)([^\p{L}\p{N}_]|$)')
        THEN 'insufficient_name'
      ELSE 'eligible' END AS gate,
 a.profile_state='unresolved' AND STARTS_WITH(a.reason_code,'context_') AS missing_orcid_cohort
FROM __RULE_POSITIONS__ p JOIN __WORK_SCOPE__ s USING(w)
JOIN `__RELEASE__.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING))
 AND a.source_updated_at=s.ts AND a.author_offset=p.k
LEFT JOIN holds h ON h.work_id=a.work_id AND h.source_updated_at=a.source_updated_at AND h.author_offset=a.author_offset
LEFT JOIN repeated d ON d.w=p.w AND d.block=p.block
LEFT JOIN held_profiles g ON a.profile_ref=g.profile_ref
WHERE a.profile_state IN ('unresolved','grouped','grouped_on_hold')
