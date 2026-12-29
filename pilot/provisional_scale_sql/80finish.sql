SELECT (SELECT COUNT(*) FROM review_selection) AS report_cases,
       (SELECT COUNT(*) FROM review_positions WHERE role='incoming') AS report_incoming_rows
