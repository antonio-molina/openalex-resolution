CREATE TEMP TABLE control_picks AS
SELECT id,chosen_ts AS selected_ts,prior_ts AS alternate_ts,new_count positions,
 review_group, review_group='agreement' AS passes_all_checks
FROM exception_test WHERE candidate
