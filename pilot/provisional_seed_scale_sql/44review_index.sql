SELECT case_id,outcome,seed,TO_HEX(left_ref) AS left_ref,TO_HEX(right_ref) AS right_ref,
 IF(final_ref IS NULL,NULL,UPPER(final_ref)) AS final_ref,lw,lk,rw,rk,aff,team,aff_left,aff_right,coauthor,op
FROM scale_review_cases ORDER BY outcome,case_id
