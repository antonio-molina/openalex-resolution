CREATE TEMP TABLE corrected_combined_edges AS
WITH together AS (
 SELECT ref_a,ref_b,2 AS priority,'same_effective_orcid' AS rule,account,
  TO_JSON_STRING(STRUCT(account,left_witness,right_witness)) AS proof_json,
  left_witness.w AS lw,left_witness.k AS lk,right_witness.w AS rw,right_witness.k AS rk
 FROM corrected_account_edges
 UNION ALL
 SELECT ref_a,ref_b,1,'same_seed_affiliation_or_coauthor',CAST(NULL AS STRING),TO_JSON_STRING(proof),
  proof.left_witness.w,proof.left_witness.k,proof.right_witness.w,proof.right_witness.k
 FROM corrected_generic_edges
)
SELECT * FROM together QUALIFY ROW_NUMBER() OVER(PARTITION BY ref_a,ref_b ORDER BY priority DESC,rule,account)=1
