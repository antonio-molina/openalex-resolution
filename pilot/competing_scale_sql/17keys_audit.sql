SELECT COUNT(*) AS works,COUNTIF(versions!=1) AS inconsistent_keys,
 (SELECT SUM(authorships) FROM broader_profiles) AS expected_memberships,
 (SELECT COUNT(*) FROM broader_memberships) AS observed_memberships
FROM broader_work_keys
