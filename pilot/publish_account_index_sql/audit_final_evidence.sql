SELECT COUNTIF(reason_code='compatible_indexed_orcid_complete_link_v1') AS moved,
 COUNTIF(JSON_TYPE(evidence)='object') AS evidence_objects,
 COUNTIF(reason_code='compatible_indexed_orcid_complete_link_v1' AND (
 JSON_VALUE(evidence,'$.effective_orcid') IS NULL OR JSON_VALUE(evidence,'$.source_witness.work_id') IS NULL
 OR JSON_VALUE(evidence,'$.target_witness.work_id') IS NULL
 OR JSON_VALUE(evidence,'$.final_profile_ref') IS DISTINCT FROM profile_ref
 OR JSON_QUERY(evidence,'$.prior_assignment_evidence') IS NOT NULL)) AS invalid
FROM `__DEST__.authorship_assignments`
