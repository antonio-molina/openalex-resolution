SELECT TO_JSON_STRING(STRUCT(j.w,j.k,j.ts,j.source,j.control_ref,j.control_state,j.account,j.year,j.period,
 j.account_stratum,j.population,j.sample_rank,j.control_explanation,j.prior_outcome,j.result,j.candidate_count,j.supported_count,
 j.best,j.runner, IF(h.ref IS NULL,NULL,STRUCT(h.n,h.names,h.account,h.example,h.established_bylines,h.first_year,h.last_year)) AS profile,
 IF(a.ref IS NULL,NULL,STRUCT(a.n,a.names,a.account,a.example,a.established_bylines,a.first_year,a.last_year)) AS runner_profile,
 r.witness.r AS control_witness,r.witness_profile AS control_witness_ref)) AS payload
FROM ef_joint j LEFT JOIN ef_history h ON h.ref=IF(j.result='unchanged_already_established',j.control_ref,j.best.target)
LEFT JOIN ef_history a ON a.ref=j.runner.target
LEFT JOIN `__ROUTES__` r ON r.source=j.source AND r.target=j.control_ref
ORDER BY j.year DESC,j.w,j.k
