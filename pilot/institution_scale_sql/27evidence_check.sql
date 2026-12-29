WITH input_totals AS (
 SELECT (SELECT COUNT(*) FROM raw_evidence) AS raw_inputs,
        (SELECT COUNT(*) FROM linked_text) AS linked_inputs,
        (SELECT COUNT(*) FROM linked_ids) AS linked_mappings,
        (SELECT COUNT(*) FROM affiliation_claims) AS input_claims
), decided AS (
 SELECT COUNT(*) AS decisions,COUNT(DISTINCT work_num) AS reviewed_works,
 SUM(ARRAY_LENGTH(raw_offsets)) AS decided_raw,SUM(ARRAY_LENGTH(linked_offsets)) AS decided_linked,
 COUNTIF(reason IN ('R','L','E','O') AND proposal IS NULL
      OR reason NOT IN ('R','L','E','O') AND proposal IS NOT NULL) AS invalid
 FROM affiliation_decisions
)
SELECT * FROM input_totals CROSS JOIN decided
