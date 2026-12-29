WITH route_stats AS (
 SELECT iteration,COUNT(*) AS new_redirects,SUM(prior_bylines) AS moved_bylines,
  SUM(IF(was_established,0,prior_bylines)) AS newly_grouped_bylines,COUNTIF(was_established) AS retired_established
 FROM corrected_routes GROUP BY iteration
)
SELECT p.iteration,COUNT(*) AS profile_groups,COUNTIF(p.promoted) AS new_established_profiles,
 SUM(p.input_profiles) AS participating_profiles,SUM(p.bylines) AS participating_bylines,
 ANY_VALUE(r.moved_bylines) AS moved_bylines,ANY_VALUE(r.newly_grouped_bylines) AS newly_grouped_bylines,
 IF(p.iteration=0,ANY_VALUE(r.retired_established),0) AS anchor_moves_in_first_stage
FROM corrected_profile_delta p LEFT JOIN route_stats r USING(iteration)
GROUP BY p.iteration ORDER BY p.iteration
