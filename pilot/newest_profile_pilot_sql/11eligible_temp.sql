CREATE TEMP TABLE missed_pilot_eligible AS
WITH options AS (
 SELECT a.provisional_ref,COUNT(DISTINCT COALESCE(o.survivor,a.established_ref)) AS target_count
 FROM `__OPTIONS__` a LEFT JOIN `__BASE__.profile_merge_routes` o ON o.previous_ref=a.established_ref
 GROUP BY a.provisional_ref
)
SELECT c.*,s.doi,CASE
 WHEN c.profile_state='grouped' AND c.account IS NOT NULL THEN 'masked_orcid'
 WHEN c.profile_state='provisional' AND f.target_count>1 THEN 'tied_established'
 WHEN c.profile_state='provisional' AND f.target_count IS NULL AND c.account IS NOT NULL THEN 'missed_orcid'
 WHEN c.profile_state='provisional' AND f.target_count IS NULL AND c.account IS NULL AND NOT c.corrected THEN 'blank_orcid'
 END AS stratum
FROM `__CORPUS__` c JOIN `__SCOPE__` s USING(w,ts)
LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=c.profile_ref LEFT JOIN options f ON f.provisional_ref=c.profile_ref
WHERE r.previous_ref IS NULL AND s.y=2026 AND c.full_name AND NOT c.explicit_hold AND NOT c.repeated
 AND NOT c.corrected AND NULLIF(TRIM(s.doi),'') IS NOT NULL
 AND c.profile_state IN ('grouped','provisional')
