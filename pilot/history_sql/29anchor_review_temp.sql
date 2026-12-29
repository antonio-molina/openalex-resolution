CREATE TEMP TABLE anchor_review AS
SELECT a.published_ref,a.origin_year,a.members_2025,a.members_2026,f.older_positions,
 f.names AS distinct_full_names,f.missing_names,f.repeated_work,f.name_or_work_conflict,
 f.cross_year_doi,f.reviewed_2025_flag,f.multiple_orcid_hold,IFNULL(g.n,0) accepted_positions
FROM anchors a JOIN joint_flags f USING(compact) LEFT JOIN eligible_groups g USING(compact)
WHERE f.name_or_work_conflict OR f.cross_year_doi OR f.reviewed_2025_flag OR f.multiple_orcid_hold
