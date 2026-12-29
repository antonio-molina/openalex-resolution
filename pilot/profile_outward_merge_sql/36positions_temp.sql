CREATE TEMP TABLE po_merge_positions AS
WITH wanted AS (
 SELECT a AS ref FROM po_merge_pairs UNION DISTINCT SELECT b FROM po_merge_pairs
 UNION DISTINCT SELECT source FROM po_merge_cohorts WHERE target_count<=24
)
SELECT d.profile_ref AS ref,d.w,d.k,d.ts,d.paper,d.block,d.account,d.profile_state
FROM `__DRAFT__` d JOIN wanted u ON u.ref=d.profile_ref
