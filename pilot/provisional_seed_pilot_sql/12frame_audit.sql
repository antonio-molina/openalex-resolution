SELECT size_band,has_account,profiles>1 AS cross_profile,COUNT(*) AS blocks,SUM(n) AS bylines
FROM seed_frame GROUP BY size_band,has_account,cross_profile
UNION ALL
SELECT 'missing_seed',FALSE,FALSE,0,COUNT(*)
FROM `__INVENTORY__` WHERE profile_state='provisional' AND IFNULL(seed,0)<=0
ORDER BY size_band,has_account,cross_profile
