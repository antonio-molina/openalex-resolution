CREATE TEMP TABLE corrected_profile_work_keys AS
WITH eligible AS (
 SELECT profile_ref FROM corrected_profile_evidence
 WHERE positions<=4096 AND works=positions AND (held=0 OR cleared) AND NOT manually_separate
  AND NOT explicit_case AND explicit_positions=0 AND repeated=0
), positions AS (
 SELECT c.profile_ref,c.w,
  NULLIF(REGEXP_REPLACE(LOWER(TRIM(s.doi)),r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)',''),'') AS doi
 FROM corrected_corpus c JOIN eligible p USING(profile_ref) JOIN `__SCOPE__` s USING(w,ts)
)
SELECT profile_ref,COUNT(DISTINCT w) AS works,COUNT(*) AS positions,
 ARRAY_AGG(DISTINCT w ORDER BY w) AS work_keys,
 ARRAY_AGG(DISTINCT doi IGNORE NULLS ORDER BY doi) AS doi_keys,
 COUNTIF(doi IS NOT NULL)-COUNT(DISTINCT doi) AS duplicate_dois
FROM positions GROUP BY profile_ref
