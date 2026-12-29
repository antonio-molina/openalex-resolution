SELECT COUNT(*) AS split_profiles,IFNULL(SUM(total_bylines-retained_bylines),0) AS moved_bylines,
       IFNULL(SUM(retained_bylines),0) AS retained_bylines,
       COUNTIF(retained_bylines=0 OR EXISTS(SELECT 1 FROM UNNEST(children) c
           WHERE c.profile_ref!=s.previous_ref AND c.profile_state!='grouped')) AS invalid
FROM split_delta s
