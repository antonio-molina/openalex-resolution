CREATE TEMP TABLE eligible_keys AS
SELECT work_num,source_updated_at
FROM scope_work WHERE eligible
