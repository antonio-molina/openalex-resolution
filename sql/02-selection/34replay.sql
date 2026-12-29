WITH recovery AS (
 SELECT c.id,passes_all_checks,c.positions,
 COUNTIF(n.ts=selected_ts) selected_rows,COUNTIF(n.ts=alternate_ts) alternate_rows,
 COUNTIF(n.ts=selected_ts AND f.ts=selected_ts AND n.ts=l.ts AND l.selected AND l.positions=c.positions
 AND ARRAY_LENGTH(n.items)=c.positions AND ARRAY_LENGTH(f.items)=c.positions) intact,
 COUNTIF(n.ts=alternate_ts AND f.ts=alternate_ts AND ARRAY_LENGTH(n.items)=c.positions AND ARRAY_LENGTH(f.items)=c.positions) reversible
 FROM control_picks c LEFT JOIN author_fields n USING(id)
 LEFT JOIN aff_fields f ON c.id=f.id AND f.ts=n.ts LEFT JOIN latest_test l ON c.id=l.id
 GROUP BY c.id,passes_all_checks,c.positions
)
SELECT passes_all_checks,COUNT(*) ids,COUNT(DISTINCT id) unique_ids,SUM(positions) positions,
 COUNTIF(selected_rows!=1 OR alternate_rows!=1 OR reversible!=1 OR intact!=1) errors
FROM recovery GROUP BY passes_all_checks ORDER BY ids DESC
