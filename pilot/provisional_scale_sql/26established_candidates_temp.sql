CREATE TEMP TABLE established_candidates AS
WITH uniquely_supported AS (
 SELECT *,COUNT(*) OVER(PARTITION BY w,k) AS candidates FROM context_hits
)
SELECT * FROM orcid_candidates
UNION ALL SELECT * EXCEPT(candidates) FROM uniquely_supported WHERE candidates=1
