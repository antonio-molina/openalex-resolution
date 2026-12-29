CREATE TEMP TABLE ar_y__R__ AS
WITH safe AS (
 SELECT r.* FROM ar_r__R__ r LEFT JOIN (SELECT DISTINCT source FROM ar_x__R__) x ON x.source=r.a
 WHERE x.source IS NULL
), voices AS (
 SELECT b AS target,source_account AS account,a AS ref FROM safe
 UNION ALL SELECT DISTINCT b,target_account,b FROM safe
), account_check AS (
 SELECT target,COUNT(DISTINCT account) AS accounts FROM voices GROUP BY target
), aliases AS (
 SELECT v.target,alias FROM voices v JOIN ar_p__P__ p USING(ref) CROSS JOIN UNNEST(p.names) alias
), histories AS (
 SELECT target,ARRAY_AGG(DISTINCT alias ORDER BY alias LIMIT 33) AS forms,COUNT(DISTINCT alias) AS count_names
 FROM aliases GROUP BY target
), safe_groups AS (
 SELECT a.target FROM account_check a JOIN histories h USING(target)
 WHERE a.accounts<=1 AND CASE WHEN h.count_names=1 THEN TRUE WHEN h.count_names>32 THEN FALSE
 ELSE likely_name_guard(TO_JSON_STRING(STRUCT(h.forms AS a,h.forms AS b)))='compatible' END
)
SELECT s.*,CONCAT('Compatible profile histories linked by ',REPLACE(s.best.reason,'_',' '),
 '. The complete resulting profile passed publication overlap, effective ORCID, name and separation checks.') AS explanation
FROM safe s JOIN safe_groups g ON g.target=s.b
