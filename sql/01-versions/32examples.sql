WITH cases AS (
 SELECT id,src_pair,older.ts earlier,newer.ts later,older.src previous_source,newer.src current_source,
 older.sid previous_id,newer.sid current_id,older.kind previous_type,newer.kind current_type,
 old_in,new_in,n_old,n_new,aff_delta_count,orcid_delta,
 CASE WHEN sensitive THEN 'review_flag'
 WHEN n_old>0 AND n_new=0 THEN 'empty_new_list'
 WHEN src_pair='journal_repository' THEN CONCAT(older.src,' to ',newer.src)
 WHEN doi_change THEN 'doi_change'
 WHEN old_in AND NOT new_in THEN 'only_old_in_works'
 WHEN src_pair='same_journal' AND old_in AND new_in AND seed_changed AND NOT raw_changed THEN 'seed_change_same_raw'
 WHEN src_pair='same_journal' AND old_in AND new_in AND raw_changed THEN 'raw_change'
 ELSE 'other' END category
 FROM pairs JOIN audit USING(id)
)
SELECT * FROM cases
QUALIFY ROW_NUMBER() OVER(PARTITION BY category ORDER BY FARM_FINGERPRINT(id),id)<=5
ORDER BY category,id
