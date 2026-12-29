SELECT (SELECT COUNT(*) FROM ct_strong_conflicts) AS contextual_conflicts,
 (SELECT COUNT(*) FROM ct_conflict_panel) AS public_panel,
 (SELECT COUNT(*) FROM (SELECT DISTINCT LEAST(a,b) AS x,GREATEST(a,b) AS y FROM ct_conflict_observations)) AS candidate_account_conflicts
