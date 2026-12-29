CREATE TEMP TABLE ct_candidates AS
SELECT source,target,name_key,supporting_papers,witnesses,
 ARRAY_LENGTH(witnesses[OFFSET(0)].common) AS shared_collaborators
FROM (__EDGE_UNION__)
