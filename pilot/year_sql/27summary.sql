SELECT status,COUNT(*) occurrences,COUNT(DISTINCT id) works,COUNT(DISTINCT proposal) proposals
FROM assignments GROUP BY status ORDER BY occurrences DESC
