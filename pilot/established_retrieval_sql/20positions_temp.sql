CREATE TEMP TABLE ef_positions AS
WITH wanted AS (
 SELECT source AS ref FROM ef_links UNION DISTINCT SELECT target FROM ef_links
)
SELECT d.profile_ref AS ref,d.w,d.k,d.ts,d.paper
FROM `__DRAFT__` d JOIN wanted u ON u.ref=d.profile_ref
