SELECT old_in,new_in,old_reason,new_reason,COUNT(*) ids,
 COUNTIF((older.src='journal' AND newer.src='repository') OR (older.src='repository' AND newer.src='journal')) switches,
 COUNTIF(older.kind='retraction' OR newer.kind='retraction' OR older.flag OR newer.flag) sensitive
FROM pairs JOIN selection USING(id)
GROUP BY old_in,new_in,old_reason,new_reason ORDER BY ids DESC
