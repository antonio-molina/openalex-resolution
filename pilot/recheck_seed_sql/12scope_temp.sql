CREATE TEMP TABLE seed_recheck_scope AS
SELECT d.* EXCEPT(doi),
       COALESCE(r.profile_ref,d.profile_ref) AS final_ref,
       NULLIF(REGEXP_REPLACE(LOWER(TRIM(st.doi)),r'^https?://(dx\.)?doi\.org/',''),'') AS doi,
       t.profile_ref AS published_source_ref,t.profile_state AS published_source_state,
       p.profile_ref AS published_witness_ref,p.profile_state AS published_witness_state,
       CASE
         WHEN t.work_id IS NULL THEN 'missing_published_source'
         WHEN t.profile_state IN ('held','grouped_on_hold') OR th.work_id IS NOT NULL THEN 'published_source_hold'
         WHEN t.profile_state='grouped' AND t.profile_ref=COALESCE(r.profile_ref,d.profile_ref)
              THEN 'already_assigned_to_survivor'
         WHEN t.profile_state!='unresolved' OR t.profile_ref IS DISTINCT FROM d.previous_profile_ref
              THEN 'published_assignment_changed'
         WHEN st.w IS NULL OR sp.w IS NULL OR d.doi IS DISTINCT FROM
            NULLIF(REGEXP_REPLACE(LOWER(TRIM(st.doi)),r'^https?://(dx\.)?doi\.org/',''),'')
              THEN 'inexact_work_version'
         WHEN st.sensitive OR sp.sensitive OR gt.w IS NOT NULL OR gp.w IS NOT NULL
              THEN 'protected_work_version'
         WHEN COALESCE(rt.authors[SAFE_OFFSET(d.k)].seed,0)!=d.seed
           OR COALESCE(rp.authors[SAFE_OFFSET(d.witness.k)].seed,0)!=d.seed OR d.seed=0
              THEN 'source_or_witness_seed_changed'
         WHEN p.work_id IS NULL OR p.profile_ref IS DISTINCT FROM COALESCE(r.profile_ref,d.profile_ref)
              THEN 'witness_reference_changed'
         WHEN p.profile_state!='grouped' OR ph.work_id IS NOT NULL THEN 'published_witness_hold'
         WHEN g.profile_ref IS NULL THEN 'missing_surviving_profile'
         WHEN g.profile_state!='grouped' OR g.replay_review_state IN ('held','hold_pending_indexed_doi_review')
              THEN 'published_profile_hold'
         WHEN onward.previous_ref IS NOT NULL THEN 'redirect_chain'
         ELSE 'eligible'
       END AS initial_status
FROM `__PROPOSALS__` d
LEFT JOIN `__RELEASE__.profile_redirects` r ON r.previous_ref=d.profile_ref
LEFT JOIN `__RELEASE__.profile_redirects` onward ON onward.previous_ref=r.profile_ref
LEFT JOIN `__RELEASE__.group_profiles` g ON g.profile_ref=COALESCE(r.profile_ref,d.profile_ref)
LEFT JOIN `__RELEASE__.authorship_assignments` t
 ON t.work_id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING))
 AND t.source_updated_at=d.ts AND t.author_offset=d.k
LEFT JOIN `__RELEASE__.authorship_assignments` p
 ON p.work_id=CONCAT('https://openalex.org/W',CAST(d.witness.w AS STRING))
 AND p.source_updated_at=d.witness.ts AND p.author_offset=d.witness.k
LEFT JOIN (SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__RELEASE__.multiple_orcid_holds`) th
 ON th.work_id=t.work_id AND th.source_updated_at=t.source_updated_at AND th.author_offset=t.author_offset
LEFT JOIN (SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__RELEASE__.multiple_orcid_holds`) ph
 ON ph.work_id=p.work_id AND ph.source_updated_at=p.source_updated_at AND ph.author_offset=p.author_offset
LEFT JOIN `__WORK_SCOPE__` st ON st.w=d.w AND st.ts=d.ts
LEFT JOIN `__WORK_SCOPE__` sp ON sp.w=d.witness.w AND sp.ts=d.witness.ts
LEFT JOIN `__RAW_CORE__` rt ON rt.w=d.w
LEFT JOIN `__RAW_CORE__` rp ON rp.w=d.witness.w
LEFT JOIN `__VERSION_GUARDS__` gt ON gt.w=d.w
LEFT JOIN `__VERSION_GUARDS__` gp ON gp.w=d.witness.w
