CREATE TEMP TABLE corrected_teams AS
SELECT c.w,ARRAY_AGG(STRUCT(c.k,c.block,c.account,n.frequency) ORDER BY c.k) AS members
FROM corrected_corpus c JOIN `__SCOPE__` s USING(w,ts)
LEFT JOIN `__RARE_NAMES__` n USING(block)
WHERE s.n<=30 AND c.full_name AND NOT c.repeated AND c.block IS NOT NULL AND NOT c.explicit_hold
 AND (c.account IS NOT NULL OR n.frequency IS NOT NULL)
GROUP BY c.w
