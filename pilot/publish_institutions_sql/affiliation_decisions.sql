WITH decisions AS (
 SELECT w.work_num,w.source_updated_at,w.authorships AS byline_size,claim_offset,SPLIT(packed,'|') AS fields
 FROM `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.work_decisions` w
 CROSS JOIN UNNEST(SPLIT(w.affiliations,CHR(59))) packed WITH OFFSET claim_offset
 WHERE w.affiliations!=''
), decoded AS (
 SELECT work_num,CONCAT('https://openalex.org/W',CAST(work_num AS STRING)) AS work_id,source_updated_at,
 byline_size,claim_offset,CAST(fields[OFFSET(0)] AS INT64) AS author_offset,
 ARRAY(SELECT CAST(x AS INT64) FROM UNNEST(SPLIT(fields[OFFSET(1)],',')) x WITH OFFSET o WHERE x!='' ORDER BY o)
 AS raw_affiliation_offsets,
 ARRAY(SELECT CAST(x AS INT64) FROM UNNEST(SPLIT(fields[OFFSET(2)],',')) x WITH OFFSET o WHERE x!='' ORDER BY o)
 AS linked_affiliation_offsets,
 fields[OFFSET(3)] AS reason_code,NULLIF(fields[OFFSET(4)],'') AS institution_id,
 ARRAY(SELECT x FROM UNNEST(SPLIT(fields[OFFSET(5)],',')) x WITH OFFSET o WHERE x!='' ORDER BY o) AS candidates
 FROM decisions
)
SELECT * EXCEPT(candidates),
 CASE WHEN reason_code IN ('R','L','E','O') THEN 'proposed'
      WHEN reason_code IN ('H','T','D','C') THEN 'held' ELSE 'unresolved' END AS affiliation_state,
 CASE reason_code
  WHEN 'R' THEN 'ror_in_raw_affiliation'
  WHEN 'L' THEN 'raw_link_and_catalog_name'
  WHEN 'E' THEN 'exact_unique_catalog_name'
  WHEN 'O' THEN 'raw_name_and_dated_public_orcid'
  WHEN 'H' THEN 'published_author_identity_on_hold'
  WHEN 'T' THEN 'sensitive_work_affiliation'
  WHEN 'D' THEN 'raw_name_and_source_link_disagree'
  WHEN 'C' THEN 'competing_institution_candidates'
  WHEN 'U' THEN 'insufficient_explicit_evidence'
  WHEN 'M' THEN 'missing_raw_affiliation'
 END AS reason,
 IF(institution_id IS NULL,candidates,[institution_id]) AS candidate_institution_ids
FROM decoded
