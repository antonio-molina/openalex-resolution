CREATE TEMP TABLE classified_account AS
WITH repeated AS (
 SELECT id,block FROM universe GROUP BY id,block HAVING COUNT(*)>1
)
SELECT p.id,p.ts,p.k,p.compact,p.block,p.doi,
 CASE
 WHEN p.sensitive THEN 'hold_sensitive'
 WHEN p.block IS NULL OR ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}\p{Nl}\p{No}]{2,}'))<2
   OR REGEXP_CONTAINS(p.block,r'(^|[^\p{L}\p{N}_])(consortium|committee|collaboration|study group|investigators|task force|network|working group)([^\p{L}\p{N}_]|$)') THEN 'hold_incomplete_or_group_name'
 WHEN f.name_or_work_conflict OR f.reviewed_2025_flag OR f.multiple_orcid_hold THEN 'hold_orcid_conflict'
 WHEN r.id IS NOT NULL THEN 'hold_repeated_name'
 WHEN f.cross_year_doi THEN 'hold_cross_year_doi'
 WHEN d.older_count>1 THEN 'hold_same_doi'
 WHEN p.byline_changed OR p.bibliography_changed OR IFNULL(a.aff_changed OR i.inst_changed,FALSE) THEN 'hold_version_change'
 ELSE 'eligible_account'
 END AS status
FROM account_positions p JOIN joint_flags f USING(compact)
LEFT JOIN doi_counts d USING(compact,doi)
LEFT JOIN repeated r USING(id,block)
LEFT JOIN version_aff a USING(id) LEFT JOIN version_inst i USING(id)
