SELECT COUNT(*) pairs,COUNT(DISTINCT id) distinct_ids,COUNTIF(missing) invalid,
 COUNTIF(candidate) candidates,COUNTIF(candidate AND coverage_loss) losses_in_candidates,
 COUNTIF(coverage_loss) losses,COUNTIF(candidate AND chosen_ts<=prior_ts) wrong_pick,
 SUM(IF(candidate,new_count,0)) positions,COUNTIF(candidate AND new_count=0) no_authors,
 COUNTIF(candidate AND (sensitive OR NOT selected OR NOT first_ok)) bad_scope
FROM controls
