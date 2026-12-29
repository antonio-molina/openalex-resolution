SELECT copies,first_ok,selected,chosen_reason,COUNT(*) ids,COUNTIF(sensitive) sensitive,
 COUNTIF(chosen_type='retraction') notices,COUNTIF(new_count=0) no_authors,
 SUM(IF(first_ok,old_count,0)) earlier_eligible_positions,
 SUM(IF(selected,new_count,0)) latest_eligible_positions,
 SUM(IF(selected,new_count,old_count)) eligible_first_positions
FROM trial GROUP BY copies,first_ok,selected,chosen_reason ORDER BY ids DESC
