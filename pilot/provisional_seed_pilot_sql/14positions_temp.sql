CREATE TEMP TABLE sampled_positions AS
SELECT i.w,i.k,i.ts,i.seed,i.previous_ref AS profile_ref,i.block,i.repeated,i.account,
       h.work_id IS NOT NULL AS held
FROM `__INVENTORY__` i JOIN sampled_seeds s USING(seed)
LEFT JOIN (SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__BASE__.multiple_orcid_holds`) h
  ON h.work_id=CONCAT('https://openalex.org/W',CAST(i.w AS STRING))
   AND h.source_updated_at=i.ts AND h.author_offset=i.k
WHERE i.profile_state='provisional'
