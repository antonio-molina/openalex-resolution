SELECT COUNTIF(reason_code IN ('recurring_distinctive_coauthor','corroborating_institution_history',
    'coauthor_and_institution_on_separate_papers')) AS moved,
 COUNTIF(NULLIF(TRIM(explanation),'') IS NULL) AS empty_explanations
FROM `__DEST__.authorship_assignments`
