SELECT
    COUNT(*) AS total_authorships,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) > 0) AS with_raw_affiliation,
    COUNTIF(ARRAY_LENGTH(institution_ids) > 0) AS with_resolved_institution,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) > 0 AND ARRAY_LENGTH(institution_ids) > 0)
        AS raw_and_resolved,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) > 0 AND ARRAY_LENGTH(institution_ids) = 0)
        AS raw_but_not_resolved,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) = 0 AND ARRAY_LENGTH(institution_ids) > 0)
        AS resolved_without_raw,
    COUNTIF(ARRAY_LENGTH(raw_affiliations) = 0 AND ARRAY_LENGTH(institution_ids) = 0)
        AS no_affiliation_information
FROM authorships_2026
WHERE author_index IS NOT NULL;
