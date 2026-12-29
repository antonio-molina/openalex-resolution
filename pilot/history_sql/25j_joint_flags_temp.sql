CREATE TEMP TABLE joint_flags AS
WITH joined AS (
 SELECT id,block,compact,FALSE AS published FROM account_positions
 UNION ALL SELECT id,block,compact,TRUE FROM prior_accounts
), aggregated AS (
 SELECT compact,COUNT(*) n,COUNT(DISTINCT block) AS names,COUNTIF(block IS NULL) AS missing_names,
 COUNT(*)>COUNT(DISTINCT id) AS repeated_work,COUNTIF(NOT published) AS older_positions
 FROM joined GROUP BY compact
), touching_doi AS (
 SELECT DISTINCT compact FROM doi_counts WHERE published_count>0
)
SELECT a.*,d.compact IS NOT NULL AS cross_year_doi,
 IFNULL(h.reviewed_2025_flag,FALSE) AS reviewed_2025_flag,
 IFNULL(h.multiple_orcid_hold,FALSE) AS multiple_orcid_hold,
 a.names!=1 OR a.missing_names>0 OR a.repeated_work AS name_or_work_conflict
FROM aggregated a LEFT JOIN touching_doi d USING(compact)
LEFT JOIN prior_holds h USING(compact)
WHERE a.older_positions>0
