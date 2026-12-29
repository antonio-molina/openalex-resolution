SELECT COUNT(*) AS focused_profiles,COUNTIF(state='provisional') AS provisional_profiles,
 SUM(IF(state='provisional',bylines,0)) AS provisional_bylines,
 COUNTIF(competing) AS competing_profiles,COUNTIF(state='grouped' AND competing) AS competing_established
FROM lm_focus
