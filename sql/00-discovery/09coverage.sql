SELECT
    COUNT(DISTINCT work_id) AS eligible_works,
    COUNT(DISTINCT IF(raw_work_found, work_id, NULL)) AS works_found_in_raw,
    COUNT(DISTINCT IF(NOT raw_work_found, work_id, NULL)) AS works_missing_from_raw,
    COUNT(DISTINCT IF(raw_work_found AND author_index IS NULL, work_id, NULL))
        AS works_without_authorships,
    COUNTIF(author_index IS NOT NULL) AS authorship_rows,
    COUNT(DISTINCT IF(author_index IS NOT NULL, openalex_author_id, NULL))
        AS distinct_openalex_authors,
    COUNT(DISTINCT IF(author_index IS NOT NULL, normalized_name, NULL))
        AS distinct_normalized_names,
    COUNTIF(author_index IS NOT NULL AND normalized_name IS NULL) AS missing_raw_names,
    COUNTIF(author_index IS NOT NULL AND openalex_author_id IS NULL)
        AS missing_resolved_author_ids,
    COUNTIF(author_index IS NOT NULL AND NULLIF(TRIM(raw_orcid), '') IS NOT NULL)
        AS authorships_with_raw_orcid,
    COUNTIF(author_index IS NOT NULL AND ARRAY_LENGTH(raw_affiliations) > 0)
        AS authorships_with_raw_affiliations,
    COUNTIF(author_index IS NOT NULL AND ARRAY_LENGTH(institution_ids) > 0)
        AS authorships_with_resolved_institutions
FROM authorships_2026;
