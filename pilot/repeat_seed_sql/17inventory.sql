SELECT COUNTIF(profile_state='unresolved') AS targets,
       COUNTIF(missing_orcid_cohort) AS missing_orcid_targets,
       COUNTIF(profile_state='unresolved' AND NOT missing_orcid_cohort) AS outside_missing_orcid_rule,
       COUNTIF(profile_state='unresolved' AND gate='eligible') AS eligible_targets,
       COUNTIF(profile_state='unresolved' AND gate='protected') AS protected_targets,
       COUNTIF(profile_state='unresolved' AND gate='prior_decline') AS prior_declines,
       COUNTIF(profile_state='unresolved' AND gate='missing_openalex_id') AS targets_without_openalex_id,
       COUNTIF(profile_state='unresolved' AND gate='insufficient_name') AS targets_without_full_name,
       COUNTIF(profile_state='grouped' AND gate='eligible') AS eligible_anchor_positions
FROM p2_inventory
