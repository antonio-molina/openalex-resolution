CREATE TEMP TABLE likely_members AS
SELECT w,k,ts,ref,state,block,seed,account,repeated,held,doi,paper,institutions,coauthors
FROM `__POSITIONS__` WHERE ref IN (
 SELECT ref FROM likely_focal UNION DISTINCT SELECT ref FROM likely_nominees
)
