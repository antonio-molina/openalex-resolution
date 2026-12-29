CREATE TEMP TABLE ct_routes AS
SELECT m.bundle,m.focal,m.profile_ref AS source,m.survivor AS target,m.rule,m.state AS source_state,
 t.state AS target_state,m.n AS moved_bylines
FROM ct_proposed_members m JOIN ct_bundle_guards b USING(bundle)
JOIN ct_profiles t ON t.profile_ref=m.survivor
WHERE b.status='safe' AND m.profile_ref!=m.survivor
