CREATE TEMP TABLE po_positions AS
WITH wanted AS (
 SELECT ref FROM po_anchors
 UNION DISTINCT SELECT source FROM po_ranked
 WHERE rule IN ('same_effective_orcid','openalex_id_with_context','cross_id_context')
)
SELECT d.profile_ref AS ref,d.w,d.k,d.ts,d.paper,d.block,d.account
FROM `__DRAFT__` d JOIN wanted u ON u.ref=d.profile_ref
