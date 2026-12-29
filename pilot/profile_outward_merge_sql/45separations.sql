WITH wanted AS (SELECT DISTINCT ref FROM po_merge_history)
SELECT s.a,s.b FROM po_merge_separations s JOIN wanted a ON s.a=a.ref JOIN wanted b ON s.b=b.ref
ORDER BY s.a,s.b
