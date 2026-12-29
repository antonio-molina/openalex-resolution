SELECT COUNTIF(reason_code IN ('same_orcid_compatible_name','same_seed_name_affiliation_topic',
          'provisional_same_orcid_name','provisional_seed_affiliation_topic','provisional_distinctive_team',
          'provisional_split_distinct_accounts') AND evidence IS NULL) AS missing_new_evidence,
       COUNTIF(JSON_VALUE(evidence,'$.legacy_evidence_json') IS NOT NULL) AS exact_text_fallbacks
FROM `__DEST__.authorship_assignments`
