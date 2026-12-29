CREATE TEMP TABLE lm_safe_names AS
SELECT x.* FROM lm_safe x JOIN lm_cluster_names c USING(target)
JOIN lm_profiles s ON x.source=s.ref JOIN lm_profiles t ON x.target=t.ref
WHERE c.result!='conflict' AND c.result!='name_history_bound'
 OR NOT EXISTS(SELECT 1 FROM UNNEST(s.names) variant WHERE variant NOT IN UNNEST(t.names))
