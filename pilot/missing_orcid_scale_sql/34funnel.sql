SELECT 'two_distinctive_collaborators' AS gate,COUNT(*) AS n FROM m_pairs
UNION ALL SELECT 'affiliation_and_team',COUNT(*) FROM m_context
UNION ALL SELECT 'pair_after_version_guard',COUNT(*) FROM m_edges
UNION ALL SELECT 'work_with_historical_guard',COUNT(*) FROM m_version_guards
UNION ALL SELECT CONCAT('clique_',decision),COUNT(*) FROM m_clique_policy GROUP BY decision
UNION ALL SELECT 'eligible_target_with_seed_candidate',COUNT(*) FROM m_inventory i
 JOIN m_seed_lookup s USING(seed) WHERE i.role='target' AND i.gate='eligible'
UNION ALL SELECT 'target_with_context_edge',COUNT(*) FROM m_neighborhoods n
 JOIN m_inventory i USING(w,k) WHERE i.role='target'
