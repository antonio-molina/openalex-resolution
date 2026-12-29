SELECT COUNT(*) AS subgroups,SUM(source_profiles) AS participating_profiles,SUM(bylines) AS participating_bylines,
 COUNTIF(established_ref IS NOT NULL) AS attachments,
 SUM(IF(established_ref IS NOT NULL,source_profiles,0)) AS attached_profiles,
 SUM(IF(established_ref IS NOT NULL,bylines,0)) AS attached_bylines,
 COUNTIF(ARRAY_LENGTH(previous_refs)!=source_profiles OR
  provisional_survivor NOT IN UNNEST(previous_refs) OR
  ARRAY_LENGTH(source_witnesses)!=2 OR source_witnesses[SAFE_OFFSET(0)].paper=source_witnesses[SAFE_OFFSET(1)].paper OR
  (established_ref IS NOT NULL AND (ARRAY_LENGTH(established_witnesses)!=2 OR
   established_witnesses[SAFE_OFFSET(0)].paper=established_witnesses[SAFE_OFFSET(1)].paper))
  OR NULLIF(TRIM(explanation),'') IS NULL) AS invalid
FROM `__DRAFT__`
