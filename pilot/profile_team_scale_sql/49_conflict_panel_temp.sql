CREATE TEMP TABLE ct_conflict_panel AS
SELECT * FROM ct_strong_conflicts
ORDER BY peers DESC,l_topic=r_topic DESC,GREATEST(l_year,r_year) DESC,a,b LIMIT 60
