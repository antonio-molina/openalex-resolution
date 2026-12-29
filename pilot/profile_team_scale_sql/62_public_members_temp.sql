CREATE TEMP TABLE ct_public_members AS
WITH occupied AS (
 SELECT source AS profile_ref FROM ct_routes_standard UNION DISTINCT SELECT target FROM ct_routes_standard
), ties AS (
 SELECT r.a,r.b,r.focal,COUNT(*) AS eligible_targets FROM ct_public_merges r JOIN ct_shortlist s
 ON s.source=r.focal AND s.target IN (r.a,r.b) AND s.tied_count=2 GROUP BY r.a,r.b,r.focal
), requested AS (
 SELECT r.*,
  IF(r.origin='tied_profile_merge' AND t.eligible_targets=2 AND v.profile_ref IS NULL,[r.a,r.b,r.focal],[r.a,r.b]) AS members
 FROM ct_public_merges r LEFT JOIN ties t USING(a,b,focal)
 LEFT JOIN occupied a ON a.profile_ref=r.a LEFT JOIN occupied b ON b.profile_ref=r.b
 LEFT JOIN occupied v ON v.profile_ref=r.focal WHERE a.profile_ref IS NULL AND b.profile_ref IS NULL
), ranked AS (
 SELECT CONCAT('public:',r.a,':',r.b) AS bundle,r.* EXCEPT(members),p.profile_ref,p.state,p.n,
  FIRST_VALUE(p.profile_ref) OVER(PARTITION BY r.a,r.b ORDER BY (p.state='grouped') DESC,
   IFNULL(p.account NOT IN UNNEST(r.accounts_eliminated),FALSE) DESC,p.n DESC,p.profile_ref) AS survivor,
  ROW_NUMBER() OVER(PARTITION BY p.profile_ref ORDER BY r.outcome='verified_misalignment_removed' DESC,r.a,r.b) AS priority
 FROM requested r CROSS JOIN UNNEST(r.members) m JOIN ct_profiles p ON p.profile_ref=m
)
SELECT * FROM ranked QUALIFY COUNTIF(priority!=1) OVER(PARTITION BY bundle)=0
