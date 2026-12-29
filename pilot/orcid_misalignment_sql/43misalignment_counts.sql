SELECT f.decision,COUNT(DISTINCT f.profile_ref) AS held_profiles,
 COUNT(DISTINCT IF(p.distinct_name,f.profile_ref,NULL)) AS profiles_with_distinct_account_name,
 COUNT(DISTINCT IF(p.coauthor_candidate,f.profile_ref,NULL)) AS candidate_profiles,
 COUNT(DISTINCT IF(p.coauthor_candidate,f.account,NULL)) AS candidate_accounts,
 COUNT(DISTINCT IF(p.coauthor_candidate,p.w,NULL)) AS candidate_works,
 COUNT(DISTINCT IF(p.coauthor_candidate,LOWER(TRIM(p.doi)),NULL)) AS candidate_dois,
 COUNTIF(p.coauthor_candidate) AS candidate_profile_work_pairs
FROM misalignment_frame f LEFT JOIN misalignment_positions p USING(profile_ref)
GROUP BY f.decision ORDER BY candidate_profiles DESC
