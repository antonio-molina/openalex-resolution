CREATE TEMP TABLE ct_tie_public_panel AS
WITH candidates AS (
 SELECT c.* FROM ct_strong_conflicts c LEFT JOIN ct_conflict_panel p ON (p.a,p.b)=(c.a,c.b)
 WHERE c.origin='tied_profile_merge' AND p.a IS NULL
)
SELECT * FROM candidates
ORDER BY focal IN UNNEST(JSON_VALUE_ARRAY(PARSE_JSON(__PILOT_REFS__))) DESC,
 peers DESC,l_topic=r_topic DESC,GREATEST(l_year,r_year) DESC,a,b LIMIT 30
