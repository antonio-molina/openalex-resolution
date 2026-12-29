CREATE TEMP TABLE scale_core AS
WITH hold_keys AS (
 SELECT DISTINCT work_id,source_updated_at,author_offset FROM `__BASE__.multiple_orcid_holds`
)
SELECT i.w,i.k,i.ts,i.seed,SAFE.FROM_HEX(SUBSTR(i.previous_ref,LENGTH('scitility-provisional:')+1)) AS ref,
       i.account,i.repeated,p.works AS profile_size,h.work_id IS NOT NULL AS held
FROM `__INVENTORY__` i JOIN `__FRAME__` f USING(seed)
JOIN `__BASE__.provisional_index` p ON p.profile_ref=i.previous_ref
LEFT JOIN hold_keys h ON h.work_id=CONCAT('https://openalex.org/W',CAST(i.w AS STRING))
 AND h.source_updated_at=i.ts AND h.author_offset=i.k
WHERE i.profile_state='provisional' AND f.profiles>1 AND f.n BETWEEN 2 AND 256
