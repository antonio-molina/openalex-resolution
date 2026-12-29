CREATE TEMP TABLE ordered_raw AS
WITH flagged AS (
 SELECT r.*,
 IFNULL(EXTRACT(YEAR FROM pub)=2026,FALSE) in_year,
 CASE WHEN pub IS NULL OR EXTRACT(YEAR FROM pub)!=2026 THEN 'out_of_year'
 WHEN doi IS NULL THEN 'missing_doi'
 WHEN kind='retraction' THEN 'notice'
 WHEN kind IS NULL OR kind NOT IN ('article','review') THEN 'other_type'
 WHEN src IS NULL THEN 'unknown_source_type'
 WHEN src='repository' THEN 'repository'
 WHEN para IS NOT FALSE THEN 'paratext_or_null' ELSE 'article_review' END reason
 FROM raw_all r
), agg AS (
 SELECT id,ARRAY_AGG(f ORDER BY ts) records,COUNT(*) copies FROM flagged f GROUP BY id
)
SELECT id,copies,records[OFFSET(0)] first_v,records[OFFSET(copies-1)] last_v,
 records[OFFSET(0)].reason IN ('notice','article_review') first_ok,
 records[OFFSET(copies-1)].reason IN ('notice','article_review') last_ok
FROM agg
