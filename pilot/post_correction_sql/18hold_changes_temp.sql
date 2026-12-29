CREATE TEMP TABLE corrected_hold_changes AS
WITH e AS (
 SELECT SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS w,author_offset AS k,source_updated_at AS ts
 FROM `__BASE__.orcid_corrections`
), touched AS (
 SELECT DISTINCT p.profile_ref FROM `__HOLD_HISTORY__` p JOIN e USING(w,k,ts) WHERE NOT p.member
), active AS (
 SELECT d.profile_ref,d.reason_code,d.decision,d.blockers,d.historic_repeated,d.repeated_work_positions,
   d.account,d.held_bylines,d.canonical_name
 FROM `__HOLD_DECISIONS__` d JOIN touched USING(profile_ref)
 JOIN `__BASE__.group_profiles` g USING(profile_ref) WHERE g.profile_state='grouped_on_hold'
   OR g.replay_review_state IN ('held','hold_pending_indexed_doi_review')
), scoped AS (
 SELECT p.*,e.w IS NOT NULL AND NOT p.member AS removed
 FROM `__HOLD_HISTORY__` p JOIN active a USING(profile_ref) LEFT JOIN e USING(w,k,ts)
), histories AS (
 SELECT profile_ref,COUNTIF(removed) AS removed_positions,COUNTIF(member) AS members,
  COUNTIF(NOT removed)-COUNT(DISTINCT IF(removed,NULL,w)) AS remaining_repeated,
  COUNTIF(NOT removed AND repeated) AS remaining_repeated_names,
  COUNTIF(NOT removed AND (raw_name IS NULL OR TRIM(raw_name)='')) AS missing_names,
  ARRAY_AGG(DISTINCT IF(removed,NULL,raw_name) IGNORE NULLS ORDER BY IF(removed,NULL,raw_name) LIMIT 65) AS raw_names
 FROM scoped GROUP BY profile_ref
), archived AS (
 SELECT profile_ref,ARRAY_AGG(DISTINCT raw_name IGNORE NULLS ORDER BY raw_name LIMIT 65) AS names
 FROM `__HOLD_INDEXED__` JOIN active USING(profile_ref) GROUP BY profile_ref
)
SELECT a.*,h.* EXCEPT(profile_ref,raw_names), ARRAY(
 SELECT DISTINCT REGEXP_REPLACE(TRIM(NORMALIZE_AND_CASEFOLD(x,NFKC)),r'\s+',' ')
 FROM UNNEST(ARRAY_CONCAT(h.raw_names,IFNULL(t.names,[]),[a.canonical_name])) x WHERE NULLIF(TRIM(x),'') IS NOT NULL
 ORDER BY 1 LIMIT 65) AS names
FROM active a JOIN histories h USING(profile_ref) LEFT JOIN archived t USING(profile_ref)
