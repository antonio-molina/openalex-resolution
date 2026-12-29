CREATE TEMP TABLE mixed_seed_holds AS
SELECT seed,COUNT(*) positions,COUNT(DISTINCT compact) accounts,
 COUNT(DISTINCT block) names,COUNT(DISTINCT id) works
FROM account_positions WHERE seed IS NOT NULL
GROUP BY seed HAVING COUNT(DISTINCT compact)>1
