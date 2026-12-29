SELECT COUNT(*) AS bylines,COUNT(DISTINCT IF(profile_state='provisional',profile_ref,NULL)) AS provisional_profiles,
       COUNTIF(profile_state='grouped_on_hold') AS unchanged_linked_holds,
       COUNTIF(profile_state='provisional') AS provisional_bylines,
       COUNTIF(profile_ref IS NULL OR reason_code IS NULL OR ts IS NULL) AS invalid,
       COUNTIF(previous_ref!=profile_ref) AS changed_references,
       COUNTIF(NOT previously_provisional AND previous_ref!=profile_ref) AS changed_established_refs
FROM draft_index
