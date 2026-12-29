CREATE TEMP TABLE exception_test AS
WITH flags AS (
 SELECT c.*,r.* EXCEPT(id),l.* EXCEPT(id),s.* EXCEPT(id),
 r.id IS NULL OR l.id IS NULL OR s.id IS NULL OR (v.id IS NULL AND (old_count>0 OR new_count>0)) invalid_extra,
 COALESCE(lost_names,0) lost_names,COALESCE(lost_orcids,0) lost_orcids,COALESCE(lost_affs,0) lost_affs,
 COALESCE(gained_names,0) gained_names,COALESCE(gained_orcids,0) gained_orcids,COALESCE(gained_affs,0) gained_affs,
 COALESCE(lost_bundles,0) lost_bundles,COALESCE(gained_bundles,0) gained_bundles
 FROM controls c LEFT JOIN roles_test r USING(id) LEFT JOIN links_test l USING(id)
 LEFT JOIN strings_test s USING(id) LEFT JOIN value_loss v USING(id)
), evidence AS (
 SELECT f.*,lost_names+lost_orcids+lost_affs>0 value_loss_flag,
 corr_changed OR role_changed OR links_changed OR txt_changed identity_fields_changed,
 fewer_corr OR fewer_links OR fewer_txt OR topic_lost extra_decline
 FROM flags f
)
SELECT e.*,CASE
 WHEN invalid_extra OR missing THEN 'invalid'
 WHEN sensitive THEN 'notice_or_flag'
 WHEN NOT selected THEN 'exit'
 WHEN NOT first_ok THEN 'entry'
 WHEN new_count=0 THEN 'empty_latest'
 WHEN coverage_loss OR extra_decline THEN 'decreased_coverage'
 WHEN value_loss_flag THEN 'missing_literal'
 WHEN lost_bundles>0 THEN 'changed_occurrence'
 WHEN NOT candidate THEN 'other_initial_difference'
 WHEN identity_fields_changed THEN 'additional_authorship_change'
 WHEN topic_changed THEN 'topic_only_on_extended_checks'
 ELSE 'agreement' END review_group
FROM evidence e
