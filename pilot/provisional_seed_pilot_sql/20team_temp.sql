CREATE TEMP TABLE exact_teams AS
SELECT i.w,i.k,i.block,i.account
FROM `__INVENTORY__` i JOIN sampled_works s USING(w,ts)
WHERE s.n<=30 AND i.full_name AND NOT i.repeated AND i.block IS NOT NULL
