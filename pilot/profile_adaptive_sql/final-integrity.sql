WITH destinations AS (
 SELECT DISTINCT target FROM ar_m10
), memberships AS (
 SELECT COALESCE(a.target,b.ref) AS ref,b.w,b.paper,b.account
 FROM ar_base b LEFT JOIN ar_m10 a ON a.source=b.ref
 JOIN destinations d ON d.target=COALESCE(a.target,b.ref)
), by_ref AS (
 SELECT ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT paper) AS papers,
 COUNT(DISTINCT account) AS account_count FROM memberships GROUP BY ref
), integrity AS (
 SELECT COUNT(*) AS audited_receiving_profiles,
 COUNTIF(n!=works) AS repeated_work_profiles,COUNTIF(n!=papers) AS repeated_paper_profiles,
 COUNTIF(account_count>1) AS multiple_orcid_profiles
 FROM by_ref
), separated AS (
 SELECT COUNTIF(COALESCE(a.target,p.a)=COALESCE(b.target,p.b)) AS violated_separations
 FROM ar_manual p LEFT JOIN ar_m10 a ON a.source=p.a LEFT JOIN ar_m10 b ON b.source=p.b
)
SELECT * FROM integrity CROSS JOIN separated
