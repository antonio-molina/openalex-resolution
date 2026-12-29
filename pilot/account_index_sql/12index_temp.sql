CREATE TEMP TABLE account_pilot_index AS
SELECT c.account,COALESCE(r.survivor,c.profile_ref) AS ref,
 COUNT(*) AS positions,COUNT(DISTINCT c.w) AS works,
 COUNTIF(c.repeated OR c.explicit_hold) AS guarded,
 COUNT(DISTINCT c.block) AS name_keys
FROM `__CORPUS__` c LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=c.profile_ref
WHERE c.account IN (SELECT account FROM account_pilot_anchors)
GROUP BY c.account,ref
