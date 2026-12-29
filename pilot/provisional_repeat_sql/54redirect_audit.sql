WITH final_refs AS (SELECT DISTINCT profile_ref FROM draft_index),
proposed AS (
 SELECT r.previous_ref,COALESCE(n.profile_ref,r.profile_ref) AS profile_ref,FALSE AS new_ref
 FROM `__BASE__.profile_redirects` r LEFT JOIN new_redirects n ON r.profile_ref=n.previous_ref
 UNION ALL SELECT previous_ref,profile_ref,TRUE FROM new_redirects
)
SELECT COUNT(*) AS redirects, COUNTIF(d.new_ref) AS new_redirects,
       COUNT(*)-COUNT(DISTINCT d.previous_ref) AS duplicate_refs,
       COUNTIF(t.profile_ref IS NULL OR d.previous_ref=d.profile_ref OR retired.previous_ref IS NOT NULL) AS invalid
FROM proposed d LEFT JOIN final_refs t ON d.profile_ref=t.profile_ref
LEFT JOIN proposed retired ON d.profile_ref=retired.previous_ref
