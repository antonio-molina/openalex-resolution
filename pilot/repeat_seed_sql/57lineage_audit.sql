WITH holds AS (SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__RELEASE__.multiple_orcid_holds`)
SELECT COUNT(*) AS positions,
       COUNTIF(r.previous_ref IS NOT NULL OR g.profile_ref IS NULL OR g.profile_state IN ('held','grouped_on_hold')
          OR g.replay_review_state IN ('held','hold_pending_indexed_doi_review')) AS invalid_recipient,
       COUNTIF(h.work_id IS NOT NULL) AS explicit_hold_changes,
       COUNTIF(d.w=__DECLINED_WORK__ AND d.k=__DECLINED_OFFSET__ AND d.ts=TIMESTAMP('__DECLINED_TIMESTAMP__')) AS declined_changes,
       COUNTIF(n.w IS NOT NULL) AS witnesses_from_latest_attachments
FROM p2_delta_numeric d
LEFT JOIN `__RELEASE__.profile_redirects` r ON r.previous_ref=d.profile_ref
LEFT JOIN `__RELEASE__.group_profiles` g ON g.profile_ref=d.profile_ref
LEFT JOIN holds h ON h.work_id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING))
 AND h.source_updated_at=d.ts AND h.author_offset=d.k
LEFT JOIN `__RELEASE__.assignment_delta` n ON n.w=d.witness.w AND n.k=d.witness.k
 AND n.ts=d.witness.ts AND n.profile_ref=d.profile_ref
