CREATE TEMP TABLE hold_profiles AS
WITH cohort AS (
 SELECT profile_ref,ANY_VALUE(reason_code) AS reason_code,COUNT(DISTINCT reason_code) AS reason_types,
        COUNT(*) AS held_bylines
 FROM hold_bylines GROUP BY profile_ref
), flags AS (
 SELECT profile_ref,MAX(SAFE_CAST(JSON_VALUE(detail_json,'$.distinct_full_names') AS INT64)) AS historical_names,
  LOGICAL_OR(JSON_VALUE(detail_json,'$.repeated_work')='true') AS historic_repeated,
  LOGICAL_OR(JSON_VALUE(detail_json,'$.cross_year_doi')='true') AS historic_duplicate_doi,
  LOGICAL_OR(JSON_VALUE(detail_json,'$.multiple_orcid_hold')='true') AS historic_orcid_case,
  LOGICAL_OR(COALESCE(SAFE_CAST(JSON_VALUE(detail_json,'$.missing_names') AS INT64),0)>0) AS historic_missing_names
 FROM `__BASE__.profile_hold_events` GROUP BY profile_ref
), explicit_profiles AS (
 SELECT profile_ref FROM `__BASE__.case_profile_holds`
 UNION DISTINCT
 SELECT a.profile_ref FROM hold_bylines a JOIN `__BASE__.multiple_orcid_holds` h
 ON h.work_id=CONCAT('https://openalex.org/W',a.w) AND h.source_updated_at=a.ts AND h.author_offset=a.k
), indexed AS (
 SELECT profile_ref,COUNT(*) AS indexed_records FROM `__RELATED__` GROUP BY profile_ref
)
SELECT c.*,g.canonical_name,
 NULLIF(REGEXP_REPLACE(UPPER(TRIM(g.orcid)),r'^HTTPS?://(?:WWW\.)?ORCID\.ORG/|[-\s]',''),'') AS account,
 g.authorships AS catalog_bylines,g.profile_state AS catalog_state,g.replay_review_state,
 f.historical_names,COALESCE(f.historic_repeated,FALSE) AS historic_repeated,
 COALESCE(f.historic_duplicate_doi,FALSE) AS historic_duplicate_doi,
 COALESCE(f.historic_orcid_case,FALSE) AS historic_orcid_case,
 COALESCE(f.historic_missing_names,FALSE) AS historic_missing_names,
 e.profile_ref IS NOT NULL AS explicit_case,i.indexed_records
FROM cohort c LEFT JOIN `__BASE__.group_profiles` g USING(profile_ref)
LEFT JOIN flags f USING(profile_ref) LEFT JOIN explicit_profiles e USING(profile_ref)
LEFT JOIN indexed i USING(profile_ref)
