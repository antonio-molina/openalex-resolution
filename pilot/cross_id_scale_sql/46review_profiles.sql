WITH refs AS (
 SELECT DISTINCT ref FROM xid_review_cases,UNNEST([best_ref,rival_ref]) ref WHERE ref IS NOT NULL
)
SELECT r.ref AS profile_ref,p.works,p.bylines,p.established,p.held,g.canonical_name,g.orcid,g.first_year,g.last_year,
 g.aliases_json
FROM refs r JOIN xid_profiles p USING(ref)
LEFT JOIN `__BASE__.group_profiles` g ON g.profile_ref=r.ref
ORDER BY profile_ref
