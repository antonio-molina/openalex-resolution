SELECT copies,first_ok OR last_ok direct,first_v.kind old_kind,last_v.kind new_kind,
 COUNT(*) ids,COUNTIF(first_v.src='repository' AND last_v.src='journal' OR first_v.src='journal' AND last_v.src='repository') switches,
 COUNTIF(first_v.src='repository' AND last_v.src='repository') repo_both,
 COUNTIF(first_v.src='journal' AND last_v.src='journal') journal_both
FROM ordered_raw GROUP BY copies,direct,old_kind,new_kind ORDER BY ids DESC,copies,direct,old_kind,new_kind
