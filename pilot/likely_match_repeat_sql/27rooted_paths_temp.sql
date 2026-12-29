CREATE TEMP TABLE lm_rooted_paths AS
SELECT a.* FROM lm_path_edges a LEFT JOIN lm_path_conflicts c USING(source)
WHERE c.source IS NULL
