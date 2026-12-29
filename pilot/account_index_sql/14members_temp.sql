CREATE TEMP TABLE account_pilot_members AS
WITH counts AS (
 SELECT account, SUM(positions) AS positions,COUNT(*) AS refs
 FROM account_pilot_index GROUP BY account
), want AS (
 SELECT DISTINCT i.ref FROM account_pilot_index i JOIN counts c USING(account)
 WHERE c.refs<=128 AND c.positions<=1024
 UNION DISTINCT SELECT profile_ref FROM account_pilot_anchors
), current_positions AS (
 SELECT c.*,COALESCE(r.survivor,c.profile_ref) AS ref
 FROM `__CORPUS__` c LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=c.profile_ref
)
SELECT c.*,g.profile_state AS current_state,g.profile_ref IS NULL AS missing_profile,
 COUNT(*) OVER(PARTITION BY c.ref) AS profile_size
FROM current_positions c JOIN want w USING(ref)
LEFT JOIN `__BASE__.group_profiles` g ON g.profile_ref=c.ref
LEFT JOIN (SELECT DISTINCT w,k FROM account_pilot_anchors) a ON a.w=c.w AND a.k=c.k
QUALIFY ROW_NUMBER() OVER(PARTITION BY c.ref ORDER BY (a.w IS NOT NULL) DESC,ts DESC,c.w DESC,c.k)<=129
