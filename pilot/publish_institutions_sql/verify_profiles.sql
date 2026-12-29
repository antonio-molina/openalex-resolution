SELECT COUNT(*) AS pairs,COUNT(DISTINCT p.profile_ref) AS profiles,COUNT(DISTINCT institution_id) AS institutions,
 SUM(p.claims) AS claims,COUNTIF(g.profile_ref IS NULL OR g.profile_state='grouped_on_hold'
 OR p.works<=0 OR p.claims<p.works OR first_observed IS NULL OR last_observed IS NULL OR first_observed>last_observed) AS errors
FROM `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.profile_institutions` p
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.group_profiles` g USING(profile_ref)
