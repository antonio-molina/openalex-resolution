SELECT (SELECT COUNT(*) FROM whole_candidates) AS candidate_merges,
       (SELECT COUNTIF(incomplete_profiles>0) FROM whole_candidates) AS incomplete_previous_groups,
       (SELECT COUNTIF(partial_profiles>1) FROM whole_candidates) AS split_reference_conflicts,
       (SELECT COUNT(*) FROM merge_winners) AS accepted_merges,
       COUNT(*) AS supporting_bylines,COUNTIF(m.previous_ref!=m.profile_ref) AS moved_bylines,
       COUNTIF(i.w IS NULL OR i.profile_state!='provisional' OR e.w IS NOT NULL) AS invalid
FROM merge_delta m LEFT JOIN inventory i USING(w,k,ts) LEFT JOIN established_delta e USING(w,k,ts)
