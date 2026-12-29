CREATE TEMP TABLE ct_routes_standard AS
SELECT m.bundle,m.focal,m.profile_ref AS source,m.survivor AS target,m.rule,m.state AS source_state,
 t.state AS target_state,m.n AS moved_bylines
FROM ct_members_checked m JOIN ct_guards_checked b USING(bundle)
JOIN ct_profiles t ON t.profile_ref=m.survivor
WHERE b.status='safe' AND m.profile_ref!=m.survivor
