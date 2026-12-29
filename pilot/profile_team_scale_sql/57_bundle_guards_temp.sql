CREATE TEMP TABLE ct_guards_checked AS
WITH papers AS (
 SELECT b.bundle,COUNT(*) AS positions,COUNT(DISTINCT h.w) AS works,COUNT(DISTINCT h.paper) AS papers,
  COUNT(DISTINCT h.account) AS accounts
 FROM ct_members_checked b JOIN ct_histories h USING(profile_ref) GROUP BY b.bundle
), separation AS (
 SELECT DISTINCT a.bundle FROM ct_members_checked a JOIN `__SEPARATIONS__` s ON a.profile_ref=s.a
 JOIN ct_members_checked b ON a.bundle=b.bundle AND b.profile_ref=s.b
)
SELECT p.*,CASE WHEN s.bundle IS NOT NULL THEN 'explicit_separation'
 WHEN p.positions!=p.works OR p.positions!=p.papers THEN 'same_paper_overlap'
 WHEN p.accounts>1 THEN 'orcid_conflict' ELSE 'safe' END AS status
FROM papers p LEFT JOIN separation s USING(bundle)
