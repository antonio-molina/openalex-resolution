SELECT COUNT(*) AS positions,COUNTIF(profile_state='provisional') AS provisional,
       COUNT(DISTINCT IF(profile_state='provisional',previous_ref,NULL)) AS provisional_profiles,
       COUNTIF(profile_state='grouped_on_hold') AS assigned_holds,
       COUNTIF(profile_state='provisional' AND account IS NOT NULL) AS provisional_with_valid_orcid,
       COUNTIF(profile_state='provisional' AND full_name AND NOT repeated AND seed!=0) AS provisional_with_name_and_seed
FROM inventory
