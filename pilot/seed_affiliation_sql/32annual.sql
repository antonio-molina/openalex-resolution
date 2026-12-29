SELECT y AS publication_year,name_operation,COUNT(*) AS proposed,COUNT(DISTINCT profile_ref) AS profiles_touched
FROM p2_delta GROUP BY y,name_operation ORDER BY y DESC,name_operation
