SELECT s.y AS publication_year,COUNT(*) AS bylines,
 COUNTIF(c.state='provisional') AS provisional_before,
 COUNTIF(COALESCE(r.target_state,c.state)='provisional') AS provisional_in_draft,
 COUNTIF(r.source IS NOT NULL) AS proposed_route_bylines,
 COUNTIF(r.target_state='grouped') AS moved_to_established,
 COUNTIF(c.state='grouped_on_hold') AS held
FROM indexed_corpus c JOIN `__SCOPE__` s USING(w,ts)
LEFT JOIN indexed_routes r ON r.source=c.ref
GROUP BY s.y ORDER BY s.y DESC
