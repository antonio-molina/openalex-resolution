CREATE TEMP TABLE context_clusters AS
WITH coherent AS (
 SELECT seed,block,affiliation_key,topic,collaborator_1,collaborator_2,
        ARRAY_AGG(STRUCT(w,k,ts) ORDER BY w,k LIMIT 257) AS members
 FROM context_group_inputs
 GROUP BY seed,block,affiliation_key,topic,collaborator_1,collaborator_2
 HAVING COUNT(*) BETWEEN 2 AND 256 AND COUNT(*)=COUNT(DISTINCT w)
   AND COUNTIF(doi!='')=COUNT(DISTINCT NULLIF(doi,''))
), identified AS (
 SELECT *,SHA256(TO_JSON_STRING(members)) AS membership_key FROM coherent
)
SELECT * FROM identified
QUALIFY ROW_NUMBER() OVER(PARTITION BY membership_key ORDER BY seed DESC,affiliation_key,topic,collaborator_1,collaborator_2)=1
