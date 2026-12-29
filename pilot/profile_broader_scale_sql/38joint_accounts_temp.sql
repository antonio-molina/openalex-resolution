CREATE TEMP TABLE os_joint_accounts AS
SELECT t.target
FROM os_byline_paper_checks t JOIN os_established p ON p.ref=t.target
LEFT JOIN os_attachment_separation s ON s.source=t.source AND s.target=t.target
WHERE t.paper_result='eligible' AND s.source IS NULL
GROUP BY t.target HAVING COUNT(DISTINCT t.account)>1 OR
 (MAX(p.account) IS NOT NULL AND COUNTIF(t.account IS NOT NULL AND t.account!=p.account)>0)
