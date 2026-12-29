CREATE TEMP TABLE misalignment_export AS
WITH candidates AS (
 SELECT DISTINCT profile_ref FROM misalignment_positions WHERE coauthor_candidate
)
SELECT p.profile_ref,p.w,CAST(p.ts AS STRING) AS ts,p.doi,p.account,p.canonical_name,p.decision,
 p.distinct_name,p.coauthor_candidate,TO_JSON_STRING(p.raw_names) AS raw_names_json,
 TO_JSON_STRING(p.observations) AS observations_json, TO_JSON_STRING(f.blockers) AS blockers_json,
 f.held_bylines
FROM misalignment_positions p JOIN candidates USING(profile_ref) JOIN misalignment_frame f USING(profile_ref)
