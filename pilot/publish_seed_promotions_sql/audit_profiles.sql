SELECT (SELECT COUNT(*) FROM `__DEST__.group_profiles`) AS established_profiles,
 (SELECT COUNT(DISTINCT profile_ref) FROM `__DEST__.group_profiles`) AS unique_established_profiles,
 (SELECT SUM(authorships) FROM `__DEST__.group_profiles`) AS established_bylines,
 (SELECT COUNT(*) FROM `__DEST__.provisional_index`) AS provisional_profiles,
 (SELECT SUM(works) FROM `__DEST__.provisional_index`) AS provisional_bylines,
 (SELECT COUNTIF(reported_orcid IS NOT NULL AND orcid IS NULL)
  FROM `__DEST__.promoted_profiles`) AS withheld_account_display,
 (SELECT COUNTIF(profile_state!='grouped' OR works!=authorships OR works<2
   OR STARTS_WITH(profile_ref,'scitility-provisional:')) FROM `__DEST__.promoted_profiles`) AS invalid_new_groups
