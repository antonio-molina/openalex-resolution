SELECT older.kind old_type,newer.kind new_type,older.src old_src,newer.src new_src,
 COUNT(*) ids,COUNTIF(older.sid=newer.sid) same_source,
 COUNTIF(older.doi!=newer.doi) doi_conflicts,COUNTIF(old_in AND new_in) both_in
FROM pairs JOIN selection USING(id)
GROUP BY old_type,new_type,old_src,new_src ORDER BY ids DESC,old_type,new_type,old_src,new_src
