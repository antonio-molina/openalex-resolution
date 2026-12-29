CREATE TEMP TABLE corrected_profile_evidence AS
WITH refs AS (
 SELECT ref_a AS profile_ref FROM corrected_combined_edges UNION DISTINCT SELECT ref_b FROM corrected_combined_edges
), explicit AS (
 SELECT DISTINCT profile_ref FROM `__BASE__.case_profile_holds`
), manual AS (
 SELECT ref AS profile_ref FROM UNNEST(__MANUAL_REFS__) ref
 UNION DISTINCT SELECT profile_ref FROM `__BASE__.profile_redirects` WHERE previous_ref IN UNNEST(__MANUAL_REFS__)
), histories AS (
 SELECT c.profile_ref,COUNT(*) AS positions,COUNT(DISTINCT c.w) AS works,
  LOGICAL_OR(c.profile_state!='provisional') AS established,
  COUNTIF(c.profile_state='grouped_on_hold') AS held,
  COUNTIF(c.explicit_hold) AS explicit_positions,COUNTIF(c.repeated) AS repeated,
  COUNTIF(c.block IS NULL OR NOT c.full_name) AS incomplete_names,
  ARRAY_AGG(DISTINCT c.account IGNORE NULLS ORDER BY c.account LIMIT 2) AS accounts,
  ARRAY_AGG(DISTINCT c.block IGNORE NULLS ORDER BY c.block LIMIT 65) AS names
 FROM corrected_corpus c JOIN refs USING(profile_ref) GROUP BY c.profile_ref
)
SELECT h.*,m.profile_ref IS NOT NULL AS manually_separate,e.profile_ref IS NOT NULL AS explicit_case,
 IFNULL(r.clear_hold,FALSE) AS cleared,
 NULLIF(REGEXP_REPLACE(UPPER(TRIM(g.orcid)),r'^HTTPS?://(?:WWW\.)?ORCID\.ORG/|[-\s]',''),'') AS catalog_account,
 COALESCE(g.canonical_name,h.names[SAFE_OFFSET(0)]) AS canonical_name
FROM histories h LEFT JOIN explicit e USING(profile_ref) LEFT JOIN manual m USING(profile_ref)
LEFT JOIN corrected_hold_recheck r USING(profile_ref) LEFT JOIN `__BASE__.group_profiles` g USING(profile_ref)
