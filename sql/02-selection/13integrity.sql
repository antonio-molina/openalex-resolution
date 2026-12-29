WITH independent AS (
 SELECT id,MAX(ts) newest,COUNT(*) copies FROM raw_all GROUP BY id
)
SELECT COUNT(*) ids,COUNT(DISTINCT w.id) unique_winners,
 COUNTIF(w.ts IS DISTINCT FROM i.newest OR w.ts IS DISTINCT FROM o.last_v.ts) wrong_version,
 COUNTIF(w.selected IS DISTINCT FROM o.last_ok OR w.positions IS DISTINCT FROM o.last_v.positions) wrong_projection,
 COUNTIF(w.id IS NULL OR i.id IS NULL OR o.id IS NULL OR i.copies!=o.copies) unmatched,
 COUNTIF(selected) selected_ids,SUM(IF(selected,positions,0)) selected_positions,
 COUNTIF(selected AND positions=0) empty_selected,COUNTIF(selected AND positions IS NULL) missing_count,
 COUNTIF(selected AND risk) selected_sensitive,COUNTIF(first_ok AND NOT selected) exits,
 COUNTIF(NOT first_ok AND selected) entries,COUNTIF(NOT first_ok AND NOT selected) neither,
 COUNTIF(NOT first_ok AND NOT selected AND (risk OR first_v.flag OR first_v.kind='retraction')) outside_sensitive
FROM latest_test w FULL JOIN independent i USING(id) FULL JOIN ordered_raw o USING(id)
