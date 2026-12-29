CREATE TEMP TABLE ta_selected_full AS
WITH sources AS (
 SELECT DISTINCT arm,source FROM ta_candidates WHERE arm IN (__ACTIVE_ARMS__)
), focal AS (
 SELECT arm,source FROM sources
 QUALIFY ROW_NUMBER() OVER(PARTITION BY arm ORDER BY FARM_FINGERPRINT(CONCAT('validate:',source)),source)<=120
)
SELECT c.* FROM ta_candidates c JOIN focal USING(arm,source)
QUALIFY ROW_NUMBER() OVER(PARTITION BY arm,source,target ORDER BY peer_pairs DESC,qw,qk,w,k)<=6
