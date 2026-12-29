CREATE TEMP TABLE anchor_review AS
SELECT a.published_ref,a.n_2026,a.earlier_positions,a.name_or_work_conflict,a.cross_year_doi,a.accepted_2025,
 f.names AS distinct_full_names,f.missing_names,f.repeated_work
FROM anchor_impact a JOIN joint_flags f USING(compact)
WHERE a.name_or_work_conflict OR a.cross_year_doi
