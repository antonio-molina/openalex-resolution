CREATE TEMP TABLE scale_delta AS
SELECT c.w,c.k,c.ts,c.seed,c.ref AS previous_ref,r.profile_ref,c.profile_size,c.held,c.repeated,c.account,
       c.ref!=r.anchor_ref AS moved_from_fragment
FROM scale_core c JOIN scale_routes r ON c.ref=r.old_ref AND c.seed=r.seed
