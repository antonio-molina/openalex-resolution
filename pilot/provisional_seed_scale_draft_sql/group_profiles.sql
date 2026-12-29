SELECT * FROM `__BASE__.group_profiles`
UNION ALL
SELECT * EXCEPT(reported_orcid) FROM `__PROFILES__`
