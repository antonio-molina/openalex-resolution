CREATE TEMP TABLE inventory AS
SELECT b.w,b.k,b.ts,b.seed,b.block,a.profile_state,
       IF(a.profile_state IN ('grouped','grouped_on_hold'),a.profile_ref,NULL) AS profile_ref,
       a.profile_ref AS previous_ref,a.reason_code AS prior_reason,b.account,b.full_name,b.repeated
FROM `__OLD_INVENTORY__` b JOIN `__BASE__.authorship_assignments` a
ON a.work_id=CONCAT('https://openalex.org/W',CAST(b.w AS STRING)) AND a.source_updated_at=b.ts AND a.author_offset=b.k
