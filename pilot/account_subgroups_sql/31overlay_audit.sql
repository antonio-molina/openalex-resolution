SELECT COUNT(*) AS positions,
 COUNTIF(COALESCE(r.target_state,c.state)='grouped') AS grouped,
 COUNTIF(COALESCE(r.target_state,c.state)='provisional') AS provisional,
 COUNTIF(COALESCE(r.target_state,c.state)='grouped_on_hold') AS held,
 COUNTIF(r.source IS NOT NULL) AS moved,
 COUNTIF(r.source IS NOT NULL AND (c.explicit_hold OR c.state!='provisional')) AS protected_moves,
 COUNTIF(c.corrected AND c.account IS NOT NULL) AS correction_error,
 COUNTIF(COALESCE(r.target,c.ref) IS NULL) AS missing_reference
FROM indexed_corpus c LEFT JOIN indexed_routes r ON c.ref=r.source
