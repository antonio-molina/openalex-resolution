SELECT n,m,COUNT(*) ids, SUM(e.future_rows) post_sept_rows,
 COUNTIF(e.dates>1) work_dates,COUNTIF(types>1) work_types, COUNTIF(dois>1) work_dois, COUNTIF(flags>1) work_flags,
 COUNTIF(r.dates>1) raw_dates,COUNTIF(r.different_date>0) date_diff,COUNTIF(other_year>0) year_diff,
 COUNTIF(sizes>1) raw_size_diff,SUM(min_size) minimum_positions,SUM(max_size) maximum_positions,
 ARRAY_AGG(work_id ORDER BY work_id LIMIT 3) examples
FROM eligible e LEFT JOIN raw_keys r USING(work_id)
GROUP BY n,m ORDER BY ids DESC
