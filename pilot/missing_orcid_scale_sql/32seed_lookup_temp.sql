CREATE TEMP TABLE m_seed_lookup AS
SELECT seed,COUNT(DISTINCT profile_ref) AS candidate_count,
       ARRAY_AGG(DISTINCT profile_ref ORDER BY profile_ref LIMIT 25) AS candidate_refs
FROM m_inventory
WHERE role='anchor' AND seed>0
GROUP BY seed
