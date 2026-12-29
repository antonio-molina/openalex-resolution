SELECT COUNT(*) AS positions,COUNTIF(profile_ref IS NULL) AS provisional,
       COUNTIF(profile_state='new_work') AS newly_eligible,COUNTIF(profile_state='held') AS lifted_holds,
       COUNTIF(profile_state='grouped_on_hold') AS assigned_holds,
       COUNTIF(profile_ref IS NULL AND account IS NOT NULL) AS provisional_with_valid_orcid,
       COUNTIF(profile_ref IS NULL AND full_name AND NOT repeated AND seed!=0) AS provisional_with_name_and_seed
FROM inventory
