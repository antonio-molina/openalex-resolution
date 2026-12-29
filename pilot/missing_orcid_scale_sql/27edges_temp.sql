CREATE TEMP TABLE m_edges AS
SELECT p.* FROM m_context p
LEFT JOIN m_version_guards a ON a.w=p.w1 LEFT JOIN m_version_guards b ON b.w=p.w2
WHERE a.w IS NULL AND b.w IS NULL
