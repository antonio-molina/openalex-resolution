SELECT COUNT(*) AS delta_bylines,
       COUNTIF(a.profile_state='grouped') AS attachments,
       COUNTIF(a.profile_state='provisional') AS merged_bylines,
       COUNTIF(a.profile_state NOT IN ('grouped','provisional')) AS invalid
FROM draft_index a WHERE a.previous_ref!=a.profile_ref
