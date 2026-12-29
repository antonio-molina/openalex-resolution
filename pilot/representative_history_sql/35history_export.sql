SELECT p.w,p.k,TO_HEX(p.profile) AS ref,p.exact_full_name,p.compatible_full_name,p.same_valid_raw_account,
 p.seed_requires_corroboration,p.grouped_control, g.account AS candidate_orcid,g.names,
 ARRAY_AGG(STRUCT(p.peer_work AS w,p.peer_offset AS k,p.peer_update AS ts)
           ORDER BY ABS(p.peer_year-p.target_year),p.peer_year DESC,p.peer_work DESC,p.peer_offset) AS peers
FROM sampled_histories p JOIN rule_profiles g USING(profile)
GROUP BY p.w,p.k,p.profile,p.exact_full_name,p.compatible_full_name,p.same_valid_raw_account,
 p.seed_requires_corroboration,p.grouped_control,g.account,g.names
ORDER BY p.w,p.k,ref
