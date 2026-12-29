CREATE TEMP TABLE broader_memberships AS
SELECT i.profile_ref,i.w,i.ts,i.k,i.profile_state,i.prior_reason AS reason_code
FROM broader_profiles p JOIN `__INVENTORY__` i USING(profile_ref)
