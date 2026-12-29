WITH mapped AS (
 SELECT source AS prior_ref,target AS profile_ref FROM `__DEST__.account_merge_routes`
 UNION DISTINCT
 SELECT target AS prior_ref,target AS profile_ref FROM `__DEST__.account_merge_routes`
)
SELECT m.profile_ref,m.prior_ref,p.w,p.k,p.ts,p.y,p.account,NULLIF(TRIM(p.name),'') AS raw_name
FROM mapped m JOIN `__DRAFT_POSITIONS__` p ON p.ref=m.prior_ref
