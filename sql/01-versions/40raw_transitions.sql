SELECT copies,first_v.in_year old_2026,last_v.in_year new_2026,first_v.reason old_reason,last_v.reason new_reason,
 first_v.src old_src,last_v.src new_src,COUNT(*) ids,
 COUNTIF(first_v.sid=last_v.sid) same_known,COUNTIF(first_v.sid!=last_v.sid) different_known,
 COUNTIF(first_v.repo AND first_v.journal OR last_v.repo AND last_v.journal) together,
 COUNTIF(first_v.repo AND first_v.journal AND last_v.repo AND last_v.journal) together_both,
 COUNTIF(first_v.repo OR last_v.repo) any_repo, COUNTIF(first_v.journal OR last_v.journal) any_journal,
 COUNTIF(first_v.doi!=last_v.doi) doi_conflicts,COUNTIF(first_v.kind IS DISTINCT FROM last_v.kind) type_change,
 COUNTIF(first_v.positions IS DISTINCT FROM last_v.positions) count_change,
 COUNTIF(first_v.positions>last_v.positions) fewer,COUNTIF(first_v.positions>0 AND last_v.positions=0) lost_lists
FROM ordered_raw GROUP BY copies,old_2026,new_2026,old_reason,new_reason,old_src,new_src
ORDER BY ids DESC,copies,old_reason,new_reason,old_src,new_src
