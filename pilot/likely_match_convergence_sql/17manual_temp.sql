CREATE TEMP TABLE lm_manual AS
WITH mapped AS (
 SELECT COALESCE(a.profile_ref,p.a) AS a,COALESCE(b.profile_ref,p.b) AS b
 FROM `__PREVIOUS_MANUAL__` p LEFT JOIN `__ACTIVE_ROUTES__` a ON p.a=a.previous_ref
 LEFT JOIN `__ACTIVE_ROUTES__` b ON p.b=b.previous_ref
)
SELECT DISTINCT LEAST(a,b) AS a,GREATEST(a,b) AS b FROM mapped WHERE a!=b
