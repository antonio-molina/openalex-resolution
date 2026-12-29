SELECT
    COUNT(*) AS total_authorships,
    COUNTIF(NULLIF(TRIM(a.raw_orcid), '') IS NOT NULL) AS authorships_with_raw_orcid,
    COUNTIF(o.validated_orcid IS NOT NULL) AS authorships_with_valid_orcid,
    COUNTIF(NULLIF(TRIM(a.raw_orcid), '') IS NOT NULL AND o.validated_orcid IS NULL)
        AS authorships_with_invalid_orcid,
    COUNT(DISTINCT o.validated_orcid) AS distinct_valid_orcids,
    ROUND(100 * SAFE_DIVIDE(COUNTIF(o.validated_orcid IS NOT NULL), COUNT(*)), 2)
        AS valid_orcid_coverage_pct
FROM authorships_2026 AS a
LEFT JOIN orcid_validation_2026 AS o ON a.raw_orcid = o.raw_orcid
WHERE a.author_index IS NOT NULL;
