SELECT COUNT(*) AS bylines,COUNT(DISTINCT IF(d.profile_state='provisional',d.profile_ref,NULL)) AS provisional_profiles,
       COUNTIF(profile_state='grouped_on_hold') AS unchanged_linked_holds,
       COUNTIF(profile_state='provisional') AS provisional_bylines,
       COUNTIF(r.previous_ref IS NOT NULL) AS uses_retired_reference
FROM draft_index d LEFT JOIN `__BASE__.profile_redirects` r ON r.previous_ref=d.profile_ref
