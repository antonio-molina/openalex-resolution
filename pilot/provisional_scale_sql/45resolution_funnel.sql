WITH overlap AS (
 SELECT w,k,COUNT(*) AS n FROM context_clusters c CROSS JOIN UNNEST(c.members) p GROUP BY w,k
)
SELECT (SELECT COUNT(*) FROM inventory i LEFT JOIN safe_accounts s USING(account)
        WHERE i.profile_ref IS NULL AND i.account IS NOT NULL AND s.account IS NULL) AS unsafe_or_indeterminate_account,
       (SELECT COUNT(*) FROM overlap WHERE n>1) AS multiple_provisional_groups,
       (SELECT COUNT(*) FROM (SELECT w,k FROM established_delta GROUP BY w,k HAVING COUNT(*)>1)) AS duplicate_existing_delta,
       (SELECT COUNT(*) FROM (SELECT w,k FROM provisional_delta GROUP BY w,k HAVING COUNT(*)>1)) AS duplicate_provisional_delta,
       (SELECT COUNT(*) FROM (SELECT w,k FROM split_delta GROUP BY w,k HAVING COUNT(*)>1)) AS duplicate_split_delta
