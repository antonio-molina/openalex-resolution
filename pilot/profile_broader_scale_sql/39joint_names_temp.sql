CREATE TEMP TABLE os_joint_names AS
WITH names AS (
 SELECT t.target,t.block AS alias
 FROM os_byline_paper_checks t LEFT JOIN os_joint_accounts a ON a.target=t.target
 LEFT JOIN os_attachment_separation s ON s.source=t.source AND s.target=t.target
 WHERE t.paper_result='eligible' AND t.rule!='same_effective_orcid' AND a.target IS NULL AND s.source IS NULL
 UNION ALL
 SELECT p.ref AS target,alias
 FROM os_established p JOIN (SELECT DISTINCT target FROM os_byline_paper_checks
    WHERE paper_result='eligible' AND rule!='same_effective_orcid') t ON t.target=p.ref
 CROSS JOIN UNNEST(p.names) alias
), clustered AS (
 SELECT target,ARRAY_AGG(DISTINCT alias IGNORE NULLS ORDER BY alias LIMIT 33) AS forms,COUNT(DISTINCT alias) AS name_count
 FROM names GROUP BY target
)
SELECT target FROM clustered
WHERE CASE WHEN name_count=1 THEN FALSE
 WHEN name_count>32 THEN TRUE
 ELSE likely_name_guard(TO_JSON_STRING(STRUCT(forms AS a,forms AS b)))!='compatible' END
