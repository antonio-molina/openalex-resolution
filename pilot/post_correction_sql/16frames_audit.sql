SELECT
 (SELECT COUNT(*) FROM corrected_account_frame) AS account_blocks,
 (SELECT COUNTIF(profiles>1 AND profiles<=64 AND positions<=256) FROM corrected_account_frame) AS bounded_multi_ref_accounts,
 (SELECT SUM(positions) FROM corrected_account_frame WHERE profiles>1 AND profiles<=64 AND positions<=256) AS account_frame_bylines,
 (SELECT COUNT(*) FROM corrected_seed_frame) AS multi_ref_seeds,
 (SELECT COUNTIF((established_refs>0 OR corrected_positions>0) AND profiles<=64 AND positions<=256) FROM corrected_seed_frame) AS generic_seeds,
 (SELECT SUM(positions) FROM corrected_seed_frame WHERE (established_refs>0 OR corrected_positions>0) AND profiles<=64 AND positions<=256) AS generic_bylines,
 (SELECT COUNTIF(established_refs=0 AND corrected_positions=0) FROM corrected_seed_frame) AS pure_provisional_unchanged_seeds,
 (SELECT COUNTIF((established_refs>0 OR corrected_positions>0) AND (profiles>64 OR positions>256)) FROM corrected_seed_frame) AS generic_oversize_seeds
