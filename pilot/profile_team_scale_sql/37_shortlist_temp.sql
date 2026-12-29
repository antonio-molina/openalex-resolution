CREATE TEMP TABLE ct_shortlist AS
WITH choices AS (
 SELECT c.*,DENSE_RANK() OVER(PARTITION BY source ORDER BY shared_collaborators DESC,supporting_papers DESC) AS ranking
 FROM ct_ranked c WHERE c.status='eligible'
)
SELECT *,COUNT(*) OVER(PARTITION BY source) AS tied_count
FROM choices WHERE ranking=1
