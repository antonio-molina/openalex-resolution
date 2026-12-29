CREATE TEMP TABLE ct_public_guard AS
WITH papers AS (
 SELECT b.bundle,COUNT(*) AS positions,COUNT(DISTINCT h.w) AS works,COUNT(DISTINCT h.paper) AS papers,
  COUNT(DISTINCT IF(c.w IS NULL,h.account,NULL)) AS accounts,
  LOGICAL_OR(h.held OR h.state='grouped_on_hold') AS held
 FROM ct_public_members b JOIN ct_histories h USING(profile_ref)
 LEFT JOIN ct_corrections c ON (h.w,h.k,h.ts,h.profile_ref,h.account)=(c.w,c.k,c.ts,c.profile_ref,c.prior_effective_orcid)
 GROUP BY b.bundle
), special AS (
 SELECT DISTINCT a.bundle FROM ct_public_members a JOIN `__SEPARATIONS__` s ON a.profile_ref=s.a
 JOIN ct_public_members b ON a.bundle=b.bundle AND b.profile_ref=s.b
)
SELECT p.*,s.bundle IS NULL AND NOT p.held AND p.positions=p.works AND p.positions=p.papers
 AND p.accounts<=IF(t.outcome IN ('supported_same_identity_with_two_accounts','context_supported_multiple_accounts'),2,1) AS safe
FROM papers p JOIN (SELECT DISTINCT bundle,outcome FROM ct_public_members) t USING(bundle)
LEFT JOIN special s USING(bundle)
