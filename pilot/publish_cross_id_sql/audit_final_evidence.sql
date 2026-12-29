SELECT COUNTIF(reason_code IN ('recurring_distinctive_coauthor','corroborating_institution_history',
    'coauthor_and_institution_on_separate_papers')) AS moved,
 COUNTIF(reason_code IN ('recurring_distinctive_coauthor','corroborating_institution_history',
    'coauthor_and_institution_on_separate_papers') AND (
    JSON_VALUE(evidence,'$.recipient_ref') IS NULL OR JSON_VALUE(evidence,'$.previous_profile_ref') IS NULL
    OR ARRAY_LENGTH(IFNULL(JSON_QUERY_ARRAY(evidence,'$.witnesses'),[]))!=2
    OR JSON_VALUE(evidence,'$.witnesses[0].source_updated_at') IS NULL
    OR JSON_VALUE(evidence,'$.witnesses[1].source_updated_at') IS NULL
    OR JSON_VALUE(evidence,'$.witnesses[0].work_id')=JSON_VALUE(evidence,'$.witnesses[1].work_id')
    OR JSON_QUERY(evidence,'$.prior_assignment_evidence') IS NOT NULL)) AS invalid
FROM `__DEST__.authorship_assignments`
