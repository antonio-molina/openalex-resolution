SELECT COUNT(*) AS positions,
 COUNTIF(profile_state='grouped') AS grouped,COUNTIF(profile_state='grouped_on_hold') AS grouped_on_hold,
 COUNTIF(profile_state='provisional') AS provisional,
 COUNTIF(reason_code='release_verified_coauthor_orcid_misalignment') AS released,
 COUNTIF(STARTS_WITH(explanation,'This byline is listed as ')
   AND ENDS_WITH(explanation,'The reported ORCID is excluded from evidence for this byline.')) AS corrected,
 COUNTIF(profile_ref IS NULL OR NULLIF(TRIM(explanation),'') IS NULL) AS invalid
FROM `__DEST__.authorship_assignments`
