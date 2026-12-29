SELECT profile_state,reason_code,COUNT(*) AS bylines,COUNT(DISTINCT profile_ref) AS profiles,
       COUNTIF(previously_provisional) AS previously_provisional,
       COUNTIF(profile_ref IS NULL OR ts IS NULL OR k IS NULL OR reason_code IS NULL) AS invalid
FROM draft_index GROUP BY profile_state,reason_code ORDER BY profile_state,reason_code
