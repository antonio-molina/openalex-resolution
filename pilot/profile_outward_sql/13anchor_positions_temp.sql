CREATE TEMP TABLE po_anchor_positions AS
SELECT d.w,d.k,d.ts,d.previous_ref AS ref,d.account,d.block,d.paper
FROM `__DRAFT__` d JOIN po_anchors a ON a.ref=d.previous_ref
WHERE d.previous_state='grouped' AND d.profile_ref=a.ref
