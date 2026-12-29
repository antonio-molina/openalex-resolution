CREATE TEMP TABLE rule_targets AS
SELECT *, ARRAY_LENGTH(refs)>24 OR account_total>24 OR seed_total>24 OR name_total>24 AS overflow
FROM target_base
