CREATE TEMP TABLE os_redirect_exceptions AS
SELECT d.previous_ref,d.profile_ref AS published_target,COALESCE(q.target,d.profile_ref) AS comparator_target,
       COALESCE(a.target,q.target,d.profile_ref) AS proposed_target,
       p.ref IS NOT NULL AS comparator_target_active
FROM `__RELEASE__.profile_redirects` d LEFT JOIN `__ROUTES__` q ON d.profile_ref=q.source
LEFT JOIN os_retired a ON COALESCE(q.target,d.profile_ref)=a.source
LEFT JOIN os_final_profiles f ON f.ref=COALESCE(a.target,q.target,d.profile_ref)
LEFT JOIN os_profiles p ON p.ref=COALESCE(q.target,d.profile_ref)
WHERE f.ref IS NULL
