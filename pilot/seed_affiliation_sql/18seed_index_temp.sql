CREATE TEMP TABLE p2_seeds AS
SELECT seed,COUNT(DISTINCT IF(profile_state='grouped',profile_ref,NULL)) AS profiles,
       COUNTIF(profile_state='unresolved') AS targets,
       COUNTIF(profile_state='unresolved' AND gate='eligible') AS eligible_targets,
       COUNTIF(profile_state='grouped' AND gate='eligible') AS eligible_anchors
FROM p2_inventory
WHERE seed>0
GROUP BY seed
HAVING COUNTIF(profile_state='grouped')>0 AND COUNTIF(profile_state='unresolved')>0
