WITH occurrences AS (
 SELECT w.work_id,w.source_updated_at,offset_idx AS author_offset,code,w.group_refs_hex,
 COUNTIF(code IN ('P','W','X')) OVER(PARTITION BY w.work_id,w.source_updated_at ORDER BY offset_idx) AS packed_index
 FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.work_versions` w
 CROSS JOIN UNNEST(SPLIT(w.dispositions,'')) code WITH OFFSET offset_idx
 WHERE LENGTH(w.dispositions)>0
)
SELECT work_id,source_updated_at,author_offset,
 CASE code
 WHEN 'W' THEN 'matched_2025_orcid_name'
 WHEN 'X' THEN 'matched_2026_orcid_name'
 WHEN 'Y' THEN 'hold_cross_year_doi'
 WHEN 'P' THEN 'proposed_orcid_name'
 WHEN 'S' THEN 'unresolved_single_account'
 WHEN 'N' THEN 'unresolved_missing_name'
 WHEN 'U' THEN 'unresolved_no_orcid'
 WHEN 'I' THEN 'hold_invalid_orcid'
 WHEN 'T' THEN 'hold_sensitive'
 WHEN 'G' THEN 'hold_incomplete_or_group_name'
 WHEN 'C' THEN 'hold_orcid_conflict'
 WHEN 'R' THEN 'hold_repeated_name'
 WHEN 'D' THEN 'hold_same_doi'
 WHEN 'V' THEN 'hold_version_change'
 END AS disposition,
 IF(code IN ('P','W','X'),UPPER(SUBSTR(o.group_refs_hex,64*(o.packed_index-1)+1,64)),
   TO_HEX(SHA256(TO_JSON_STRING(STRUCT('occurrence-v2' AS policy,o.work_id AS id,
      o.source_updated_at AS ts,o.author_offset AS k))))) AS provisional_identity_ref
FROM occurrences o
