SELECT COUNT(*) AS reassigned_bylines,COUNT(DISTINCT s.previous_ref) AS split_profiles,
       COUNT(DISTINCT s.profile_ref) AS new_partitions,
       COUNTIF(i.w IS NULL OR i.profile_ref IS DISTINCT FROM s.previous_ref OR i.profile_state!='grouped'
          OR d.w IS NOT NULL OR p.w IS NOT NULL) AS invalid
FROM split_delta s LEFT JOIN inventory i USING(w,k,ts) LEFT JOIN established_delta d USING(w,k)
LEFT JOIN provisional_delta p USING(w,k)
