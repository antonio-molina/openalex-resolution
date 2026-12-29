CREATE TEMP TABLE review_export AS
WITH codes AS (
 SELECT id,ts,k,proposal,
 CASE status
 WHEN 'proposed_orcid_name' THEN 'P'
 WHEN 'matched_2025_orcid_name' THEN 'W'
 WHEN 'matched_2026_orcid_name' THEN 'X'
 WHEN 'hold_cross_year_doi' THEN 'Y'
 WHEN 'unresolved_single_account' THEN 'S'
 WHEN 'unresolved_missing_name' THEN 'N'
 WHEN 'unresolved_no_orcid' THEN 'U'
 WHEN 'hold_invalid_orcid' THEN 'I'
 WHEN 'hold_sensitive' THEN 'T'
 WHEN 'hold_incomplete_or_group_name' THEN 'G'
 WHEN 'hold_orcid_conflict' THEN 'C'
 WHEN 'hold_repeated_name' THEN 'R'
 WHEN 'hold_same_doi' THEN 'D'
 WHEN 'hold_version_change' THEN 'V' ELSE '?' END code
 FROM assignments
), packed AS (
 SELECT id,ts,STRING_AGG(code,'' ORDER BY k) dispositions,
 IFNULL(STRING_AGG(IF(code IN ('P','W','X'),proposal,NULL),'' ORDER BY k),'') refs
 FROM codes GROUP BY id,ts
)
SELECT h.id,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',h.ts,'UTC') ts,
 IFNULL(p.dispositions,'') dispositions,IFNULL(p.refs,'') refs
FROM history h LEFT JOIN packed p USING(id,ts)
WHERE h.ts=h.latest AND h.eligible
