SELECT COUNTIF(previous_state='grouped_on_hold') AS original_holds,
 COUNTIF(previous_state='grouped_on_hold' AND profile_state!='grouped_on_hold') AS holds_lifted,
 COUNTIF(previous_state='grouped_on_hold' AND node!=previous_ref) AS incompatible_held_bylines_split,
 COUNTIF(previous_state='grouped_on_hold' AND profile_ref!=previous_ref) AS held_bylines_moved,
 COUNTIF(previous_state='provisional' AND profile_state='grouped') AS newly_established,
 COUNTIF(profile_ref!=previous_ref AND NULLIF(TRIM(final_explanation),'') IS NULL) AS missing_moved_explanations,
 COUNTIF(previous_state='grouped_on_hold' AND NULLIF(TRIM(final_explanation),'') IS NULL) AS missing_hold_explanations
FROM lm_final
