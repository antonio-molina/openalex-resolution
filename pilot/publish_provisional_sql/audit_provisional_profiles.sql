SELECT COUNT(*) AS profiles,COUNT(DISTINCT profile_ref) AS unique_profiles,SUM(authorships) AS bylines,
       COUNTIF(works=1) AS one_work_profiles,COUNTIF(works>1) AS multi_work_profiles,
       COUNTIF(profile_state!='provisional' OR orcid IS NOT NULL OR works<1 OR works!=authorships
          OR canonical_name IS NULL OR NOT STARTS_WITH(profile_ref,'scitility-provisional:')) AS invalid
FROM `__DEST__.provisional_profiles`
