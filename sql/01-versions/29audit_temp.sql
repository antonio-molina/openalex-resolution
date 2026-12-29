CREATE TEMP TABLE audit AS
SELECT id,old_in,new_in,old_reason,new_reason,
 CASE WHEN (older.src='journal' AND newer.src='repository') OR (older.src='repository' AND newer.src='journal') THEN 'journal_repository'
 WHEN older.src='journal' AND newer.src='journal' AND older.sid=newer.sid THEN 'same_journal'
 ELSE 'other' END src_pair,
 IFNULL(older.kind='retraction' OR newer.kind='retraction' OR older.flag OR newer.flag,FALSE) OR older.flag IS DISTINCT FROM newer.flag sensitive,
 older.doi IS DISTINCT FROM newer.doi doi_change,
 older.sid IS DISTINCT FROM newer.sid OR older.src IS DISTINCT FROM newer.src source_change,
 older.pub IS DISTINCT FROM newer.pub date_change,older.kind IS DISTINCT FROM newer.kind kind_change,
 older.created IS DISTINCT FROM newer.created creation_change,older.para IS DISTINCT FROM newer.para para_change,
 n_old IS DISTINCT FROM older.positions OR n_new IS DISTINCT FROM newer.positions count_error,
 n_old,n_new,raw_changed,bag_changed,seed_changed,orcid_delta,name_delta,
 aff_changed,aff_delta_count,title_changed,title_lost
FROM pairs JOIN selection USING(id) JOIN author_delta USING(id) JOIN aff_delta USING(id) JOIN title_delta USING(id)
