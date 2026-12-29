CREATE TEMP TABLE corrected_generic_edges AS
WITH all_edges AS (__FEATURE_EDGE_UNION__)
SELECT * FROM all_edges QUALIFY ROW_NUMBER() OVER(PARTITION BY ref_a,ref_b
 ORDER BY proof.kind IN ('shared_valid_coauthor_orcid','shared_rare_coauthor_name') DESC,
 proof.left_name=proof.right_name DESC,proof.left_witness.w DESC,proof.right_witness.w DESC,proof.seed,proof.signature)=1
