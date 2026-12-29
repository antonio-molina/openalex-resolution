CREATE TEMP TABLE anchor_impact AS
WITH overlaps AS (
 SELECT DISTINCT a.published_ref FROM classified_account c JOIN prior_accounts a
 ON c.compact=a.compact AND c.doi=a.doi WHERE a.code='P'
), both_years AS (
 SELECT a.*,f.earlier_positions,f.names!=1 OR f.missing_names>0 OR f.repeated_work AS name_or_work_conflict,
 o.published_ref IS NOT NULL AS cross_year_doi
 FROM anchors a JOIN joint_flags f USING(compact) LEFT JOIN overlaps o USING(published_ref)
 WHERE f.earlier_positions>0
)
SELECT p.*,IFNULL(g.n,0) accepted_2025
FROM both_years p LEFT JOIN eligible_groups g USING(published_ref)
