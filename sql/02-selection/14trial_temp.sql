CREATE TEMP TABLE trial AS
SELECT o.id,copies,first_v.ts prior_ts,w.ts chosen_ts,selected,first_ok,first_v.reason prior_reason,last_v.reason chosen_reason,
 first_v.kind prior_type,last_v.kind chosen_type,first_v.positions old_count,w.positions new_count,
 first_v.doi IS DISTINCT FROM last_v.doi doi_change,
 first_v.doi!=last_v.doi conflicting_doi,
 first_v.pub IS DISTINCT FROM last_v.pub date_change,
 first_v.created IS DISTINCT FROM last_v.created created_change,
 first_v.kind IS DISTINCT FROM last_v.kind type_change,
 first_v.sid IS DISTINCT FROM last_v.sid OR first_v.src IS DISTINCT FROM last_v.src source_change,
 first_v.para IS DISTINCT FROM last_v.para para_change,
 first_v.flag IS DISTINCT FROM last_v.flag flag_change,
 IFNULL(first_v.flag OR last_v.flag OR first_v.kind='retraction' OR last_v.kind='retraction',FALSE)
 OR first_v.flag IS DISTINCT FROM last_v.flag sensitive
FROM ordered_raw o JOIN latest_test w USING(id)
WHERE first_ok OR selected
