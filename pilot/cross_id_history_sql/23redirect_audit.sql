SELECT COUNT(DISTINCT r.previous_ref) AS retired_references,
 (SELECT COUNT(*) FROM xhist_positions) AS positions,
 (SELECT COUNT(*) FROM xhist_evidence) AS evidence_rows,
 (SELECT COUNT(*) FROM xhist_frame) AS panel_size
FROM `__BASE__.profile_redirects` r JOIN (SELECT DISTINCT ref FROM xhist_positions) p ON r.previous_ref=p.ref
