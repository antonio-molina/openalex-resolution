SELECT DATE_TRUNC(DATE(older.ts),MONTH) old_month, DATE_TRUNC(DATE(newer.ts),MONTH) new_month,
 COUNT(*) ids, COUNTIF(older.sid=newer.sid) same_source,
 COUNTIF(older.positions IS DISTINCT FROM newer.positions) count_diff
FROM pairs GROUP BY old_month,new_month ORDER BY ids DESC,old_month,new_month
