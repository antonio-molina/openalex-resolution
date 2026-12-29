CREATE TEMP TABLE misalignment_frame AS
SELECT profile_ref,account,canonical_name,decision,name_state,blockers,held_bylines,explicit_case,
       historic_repeated,historic_duplicate_doi
FROM hold_review_decisions
WHERE NOT release_hold
