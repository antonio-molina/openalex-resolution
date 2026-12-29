SELECT review_group,candidate,COUNT(*) ids,COUNTIF(selected) selected_ids,SUM(IF(selected,new_count,0)) included_positions,
 COUNTIF(coverage_loss) losses,COUNTIF(value_loss_flag) lost_values,COUNTIF(new_count=0) empty
FROM exception_test GROUP BY review_group,candidate ORDER BY ids DESC
