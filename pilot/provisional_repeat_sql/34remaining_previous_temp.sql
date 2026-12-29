CREATE TEMP TABLE remaining_previous AS
SELECT i.previous_ref,COUNT(*) AS original_n,COUNTIF(d.w IS NULL) AS remaining_n,
       COUNTIF(d.w IS NOT NULL)>0 AND COUNTIF(d.w IS NULL)>0 AS partial_attachment
FROM `__OLD_GROUPS__` g JOIN inventory i USING(w,k,ts) LEFT JOIN established_delta d USING(w,k,ts)
WHERE i.profile_state='provisional'
GROUP BY i.previous_ref
