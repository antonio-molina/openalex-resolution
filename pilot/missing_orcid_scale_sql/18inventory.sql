SELECT role,gate,COUNT(*) AS positions
FROM m_inventory GROUP BY role,gate ORDER BY role,gate
