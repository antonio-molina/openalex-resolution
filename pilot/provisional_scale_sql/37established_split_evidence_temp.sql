CREATE TEMP TABLE established_split_evidence AS
WITH conflicted AS (
 SELECT profile_ref,'distinct_valid_raw_orcids' AS reason_code,n AS positions
 FROM profile_catalog WHERE account_count>1
), duplicate_works AS (
 SELECT profile_ref,'same_work_multiple_positions' AS reason_code,SUM(n) AS positions
 FROM (SELECT profile_ref,w,COUNT(*) AS n FROM inventory WHERE profile_ref IS NOT NULL
       GROUP BY profile_ref,w HAVING COUNT(*)>1)
 GROUP BY profile_ref
)
SELECT * FROM conflicted UNION ALL SELECT * FROM duplicate_works
