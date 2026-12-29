SELECT copies,first_ok,last_ok,COUNT(*) ids,
 COUNTIF(first_v.in_year AND last_v.in_year) all_dated_2026,
 COUNTIF(first_v.kind='retraction' OR last_v.kind='retraction' OR first_v.flag OR last_v.flag) sensitive,
 COUNTIF(first_v.flag IS DISTINCT FROM last_v.flag) flag_changes,
 COUNTIF(first_v.pub IS DISTINCT FROM last_v.pub) pub_changes,
 COUNTIF(first_v.created IS DISTINCT FROM last_v.created) created_changes,
 COUNTIF(first_v.sid IS DISTINCT FROM last_v.sid) source_changes,
 COUNTIF(first_v.doi IS DISTINCT FROM last_v.doi) doi_changes,
 MIN(first_v.ts) earliest_first,MAX(first_v.ts) latest_first,MIN(last_v.ts) earliest_last,MAX(last_v.ts) latest_last,
 SUM(IF(first_ok,first_v.positions,0)) first_positions,SUM(IF(last_ok,last_v.positions,0)) latest_positions
FROM ordered_raw GROUP BY copies,first_ok,last_ok ORDER BY ids DESC
