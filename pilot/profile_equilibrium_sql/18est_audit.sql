SELECT COUNTIF(accepted) AS routes,SUM(IF(accepted,bylines,0)) AS merged_bylines,
 COUNTIF(NOT accepted) AS joint_blocks,
 (SELECT COUNT(*) FROM eq_est_pairs) AS supported_pair_candidates,
 COUNTIF(accepted AND (source_witness.w=target_witness.w OR source_witness.paper=target_witness.paper
                        OR source_witness.ts IS NULL OR target_witness.ts IS NULL)) AS invalid
FROM eq_est_draft
