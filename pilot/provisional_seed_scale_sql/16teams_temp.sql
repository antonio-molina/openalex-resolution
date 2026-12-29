CREATE TEMP TABLE scale_teams AS
SELECT i.w,
 ARRAY_AGG(STRUCT(i.k,i.block,i.account,COALESCE(f.frequency,65) AS frequency) ORDER BY i.k) AS members
FROM `__INVENTORY__` i JOIN `__SCOPE__` s USING(w,ts)
LEFT JOIN scale_rare_names f USING(block)
WHERE s.n<=30 AND i.full_name AND NOT i.repeated AND i.block IS NOT NULL
  AND (i.account IS NOT NULL OR f.frequency IS NOT NULL)
GROUP BY i.w
