CREATE TEMP TABLE established_aliases AS
SELECT d.previous_ref,d.profile_ref
FROM `__BASE__.profile_redirects` d
WHERE EXISTS (SELECT 1 FROM broader_profiles p WHERE p.profile_ref=d.profile_ref)
   OR EXISTS (SELECT 1 FROM broader_profiles p WHERE p.profile_ref=d.previous_ref)
