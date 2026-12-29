WITH by_ref AS (
 SELECT profile_ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT account) AS account_count,
 COUNT(DISTINCT STRUCT_KEY) AS exact_count
 FROM (SELECT p.*,FORMAT('%d:%d:%d',w,k,UNIX_MICROS(ts)) AS STRUCT_KEY
 FROM `__DEST__.affected_membership` p) GROUP BY profile_ref
)
SELECT COUNT(*) AS affected_profiles,SUM(n) AS affected_bylines,
 COUNTIF(n!=works OR exact_count!=n OR account_count>1) AS invalid
FROM by_ref
