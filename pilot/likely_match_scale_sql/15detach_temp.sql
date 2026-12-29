CREATE TEMP TABLE lm_detach AS
SELECT n.ref,n.block
FROM lm_names n JOIN lm_initial i USING(ref)
WHERE n.held>0 AND i.n>1 AND n.block IS NOT NULL AND i.core.block IS NOT NULL AND n.block!=i.core.block
 AND likely_name_guard(TO_JSON_STRING(STRUCT([n.block] AS a,[i.core.block] AS b)))='conflict'
