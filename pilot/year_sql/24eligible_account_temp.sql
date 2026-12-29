CREATE TEMP TABLE classified_account AS
WITH d26 AS (
 SELECT compact,doi,COUNT(*) n FROM prior_accounts GROUP BY compact,doi
), classified AS (
 SELECT p.*, f.n account_occurrences,
 COUNT(*) OVER(PARTITION BY p.compact,p.doi)>1 AS same_doi_2025,
 IFNULL(d26.n,0)>0 AS same_doi_2026,
 f.names!=1 OR f.missing_names>0 OR f.repeated_work AS account_conflict,
 IFNULL(a.aff_changed OR i.inst_changed,FALSE) AS affiliation_changed
 FROM account_positions p JOIN joint_flags f USING(compact)
 LEFT JOIN d26 USING(compact,doi)
 LEFT JOIN version_aff a USING(id) LEFT JOIN version_inst i USING(id)
), repeated AS (
 SELECT id,block FROM universe WHERE id IN (SELECT id FROM account_positions)
 GROUP BY id,block HAVING COUNT(*)>1
)
SELECT c.*,
 CASE
 WHEN sensitive THEN 'hold_sensitive'
 WHEN block IS NULL OR ARRAY_LENGTH(REGEXP_EXTRACT_ALL(block,r'[\p{L}\p{Nl}\p{No}]{2,}'))<2
   OR REGEXP_CONTAINS(block,r'(^|[^\p{L}\p{N}_])(consortium|committee|collaboration|study group|investigators|task force|network|working group)([^\p{L}\p{N}_]|$)') THEN 'hold_incomplete_or_group_name'
 WHEN account_conflict THEN 'hold_orcid_conflict'
 WHEN r.id IS NOT NULL THEN 'hold_repeated_name'
 WHEN same_doi_2026 THEN 'hold_cross_year_doi'
 WHEN same_doi_2025 THEN 'hold_same_doi'
 WHEN affiliation_changed OR byline_changed OR bibliography_changed THEN 'hold_version_change'
 ELSE 'eligible_account'
 END status
FROM classified c LEFT JOIN repeated r USING(id,block)
