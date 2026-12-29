CREATE TEMP TABLE indexed_corpus AS
SELECT c.w,c.k,c.ts,COALESCE(r.survivor,c.profile_ref) AS ref,
 IF(r.previous_ref IS NOT NULL,'grouped',c.profile_state) AS state,
 c.account,c.corrected,c.repeated,c.explicit_hold,c.block
FROM `__CORPUS__` c LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=c.profile_ref
