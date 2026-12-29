CREATE TEMP TABLE p2_hits AS
SELECT t.w,t.k,t.y,t.ts,t.seed,t.profile_ref AS previous_profile_ref,t.block AS target_name,
       a.profile_ref,a.block AS peer_name, a.witness,n.name_operation,
       t.affiliation_offset,t.affiliation_key
FROM p2_aff t JOIN p2_anchor_evidence a USING(seed,affiliation_key)
JOIN p2_compatible_names n ON n.target_name=t.block AND n.peer_name=a.block
WHERE t.profile_state='unresolved'
QUALIFY ROW_NUMBER() OVER (PARTITION BY t.w,t.k,a.profile_ref ORDER BY
  CASE n.name_operation WHEN 'normalized_full_name' THEN 0 WHEN 'equivalent_name_tokens' THEN 1 ELSE 2 END,
  a.witness.y DESC,a.witness.w,a.witness.k,t.affiliation_offset,a.witness.affiliation_offset)=1
