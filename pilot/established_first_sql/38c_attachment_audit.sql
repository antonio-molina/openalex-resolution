WITH target_counts AS (
 SELECT provisional_ref,MAX(competing_targets) AS targets FROM established_attachment_options GROUP BY provisional_ref
), sized AS (
 SELECT established_ref,COUNT(*) AS n FROM established_attachment_options WHERE competing_targets=1 GROUP BY established_ref
)
SELECT (SELECT COUNT(*) FROM target_counts) AS provisional_candidates,
 (SELECT COUNTIF(targets>1) FROM target_counts) AS tied_best_targets,
 (SELECT COUNTIF(targets=1) FROM target_counts) AS unique_best_targets,
 (SELECT COUNTIF(n>=64) FROM sized) AS oversized_anchor_groups,
 (SELECT COUNTIF(decision='supported') FROM first_attachment_groups) AS accepted_first_stage_groups,
 (SELECT COALESCE(SUM(IF(decision='supported',attachments,0)),0) FROM first_attachment_groups) AS accepted_provisional_profiles,
 (SELECT COUNTIF(decision!='supported') FROM first_attachment_groups) AS deferred_anchor_groups
