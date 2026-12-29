WITH archived AS (
 SELECT COUNT(*) AS edges,COUNT(DISTINCT source) AS sources FROM lm_archived_edges
), rebuilt AS (
 SELECT COUNT(*) AS edges,COUNT(DISTINCT source) AS sources FROM lm_native_edges
), eligible AS (
 SELECT COUNT(*) AS edges,COUNT(DISTINCT source) AS sources FROM lm_mapped WHERE constraint_result='eligible'
)
SELECT a.edges AS archived_edges,a.sources AS archived_sources,
 b.edges AS rebuilt_edges,b.sources AS rebuilt_sources,e.edges AS eligible_edges,e.sources AS eligible_sources
FROM archived a CROSS JOIN rebuilt b CROSS JOIN eligible e
