SELECT source AS previous_ref,target AS profile_ref,t.* EXCEPT(source,target)
FROM `__TRANSPORT__` t
