CREATE TEMP TABLE corrected_pair_screen AS
SELECT e.*,a.names AS a_names,b.names AS b_names,
 CASE
 WHEN a.manually_separate OR b.manually_separate THEN 'reviewed_separate'
 WHEN a.explicit_case OR b.explicit_case OR a.explicit_positions>0 OR b.explicit_positions>0
   OR (a.held>0 AND NOT a.cleared) OR (b.held>0 AND NOT b.cleared) THEN 'existing_identity_hold'
 WHEN (SELECT COUNT(DISTINCT account) FROM UNNEST(ARRAY_CONCAT(a.accounts,b.accounts)) account)>1 THEN 'conflicting_effective_orcids'
 WHEN a.positions>4096 OR b.positions>4096 OR ARRAY_LENGTH(a.names)>64 OR ARRAY_LENGTH(b.names)>64 THEN 'profile_search_limit'
 WHEN a.repeated>0 OR b.repeated>0 THEN 'repeated_name_on_work'
 WHEN a.works!=a.positions OR b.works!=b.positions OR x.duplicate_dois>0 OR y.duplicate_dois>0
   OR EXISTS(SELECT 1 FROM UNNEST(x.work_keys) w WHERE w IN UNNEST(y.work_keys))
   OR EXISTS(SELECT 1 FROM UNNEST(x.doi_keys) d WHERE d IN UNNEST(y.doi_keys)) THEN 'same_work_or_doi'
 WHEN x.positions IS DISTINCT FROM a.positions OR y.positions IS DISTINCT FROM b.positions THEN 'incomplete_profile_history'
 WHEN an.verdict='conflict' OR bn.verdict='conflict' THEN 'existing_incompatible_names'
 WHEN ARRAY_LENGTH(a.names)=0 OR ARRAY_LENGTH(b.names)=0 THEN 'missing_or_incomplete_name'
 ELSE 'check_names' END AS initial
FROM corrected_combined_edges e JOIN corrected_profile_evidence a ON a.profile_ref=e.ref_a
JOIN corrected_profile_evidence b ON b.profile_ref=e.ref_b
LEFT JOIN corrected_profile_work_keys x ON x.profile_ref=e.ref_a
LEFT JOIN corrected_profile_work_keys y ON y.profile_ref=e.ref_b
LEFT JOIN corrected_internal_name_verdicts an ON an.profile_ref=e.ref_a
LEFT JOIN corrected_internal_name_verdicts bn ON bn.profile_ref=e.ref_b
