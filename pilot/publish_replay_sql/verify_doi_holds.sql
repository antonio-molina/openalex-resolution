WITH counts AS (
 SELECT w.work_id,w.authors_count,
  COUNT(a.author_offset) AS n,COUNT(DISTINCT a.author_offset) AS unique_offsets,
  COUNTIF(a.author_offset<0 OR a.author_offset>=w.authors_count OR a.disposition!='hold_importer_doi_only'
   OR a.profile_ref IS DISTINCT FROM TO_HEX(SHA256(TO_JSON_STRING(
    STRUCT('occurrence-v2' AS policy,w.work_id AS id,w.source_updated_at AS ts,a.author_offset AS k))))) AS errors
 FROM `__DEST__.doi_only_works` w LEFT JOIN `__DEST__.doi_only_authorships` a USING(work_id)
 GROUP BY w.work_id,w.authors_count
), related AS (
 SELECT p.profile_ref,p.profile_state,COUNT(*) AS n,
  COUNTIF(p.profile_state IS DISTINCT FROM h.prior_profile_state OR a.author_offset IS NULL) AS errors
 FROM `__DEST__.related_profile_reviews` h
 LEFT JOIN `__BASE__.group_profiles` p USING(profile_ref)
 LEFT JOIN `__DEST__.doi_only_authorships` a USING(work_id,author_offset)
 GROUP BY p.profile_ref,p.profile_state
)
SELECT COUNT(*) AS works,SUM(n) AS positions,COUNTIF(n=0) AS empty_works,
 COUNTIF(n!=authors_count OR n!=unique_offsets OR (n>0 AND errors>0)) AS work_errors,
 (SELECT COUNT(*) FROM `__DEST__.doi_only_authorships`) AS raw_positions,
 (SELECT COUNT(*) FROM `__DEST__.doi_only_affiliation_holds`) AS affiliation_holds,
 (SELECT COUNT(DISTINCT profile_ref) FROM related) AS related_groups,
 (SELECT COUNTIF(profile_state='grouped_on_hold') FROM related) AS related_groups_already_held,
 (SELECT SUM(n) FROM related) AS related_rows,
 (SELECT SUM(errors) FROM related) AS related_errors
FROM counts
