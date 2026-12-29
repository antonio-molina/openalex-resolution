WITH base AS (
 SELECT id, publicationDate, EXTRACT(YEAR FROM publicationDate) AS y,
   type, isParatext, source.sourceType AS src, doi
 FROM `singular-ally-404614.openalex_sept26.works`
)
SELECT CASE WHEN y IS NULL THEN 'missing' WHEN y<2014 THEN 'before'
 WHEN y>2026 THEN 'after' ELSE CAST(y AS STRING) END AS period,
 COUNT(*) work_rows, COUNT(DISTINCT id) distinct_ids,
 COUNTIF(id IS NULL) missing, COUNTIF(TRIM(id)='') blank,
 COUNTIF(NOT REGEXP_CONTAINS(id,r'^https://openalex.org/W[0-9]+$')) other_format,
 MIN(publicationDate) first_date, MAX(publicationDate) last_date,
 COUNTIF(IFNULL(type IN ('article','review') AND src!='repository' AND doi IS NOT NULL AND isParatext IS FALSE AND y>=2014,FALSE)) article_branch,
 COUNTIF(type='retraction' AND doi IS NOT NULL) notice_branch
FROM base GROUP BY period ORDER BY period
