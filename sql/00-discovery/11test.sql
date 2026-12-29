WITH distinct_orcids AS (SELECT raw_orcid FROM UNNEST(["https://orcid.org/0000-0002-1825-0097", "0000-0002-1825-0098", "0000000218250097", "  000000000000001x  ", "000000000000001X", "", "malformed", null]) raw_orcid),
normalized AS (
    SELECT raw_orcid,
        REGEXP_REPLACE(
            REGEXP_REPLACE(
                UPPER(TRIM(raw_orcid)),
                r'^HTTPS?://(WWW\.)?ORCID\.ORG/', ''
            ),
            r'[-\s]', ''
        ) AS compact_orcid
    FROM distinct_orcids
),
checksummed AS (
    SELECT raw_orcid, compact_orcid,
        CASE WHEN REGEXP_CONTAINS(compact_orcid, r'^[0-9]{15}[0-9X]$')
            THEN (
                SELECT MOD(
                    12 - MOD(SUM(
                        SAFE_CAST(SUBSTR(compact_orcid, i + 1, 1) AS INT64)
                        * CAST(POW(2, 15 - i) AS INT64)
                    ), 11),
                    11
                )
                FROM UNNEST(GENERATE_ARRAY(0, 14)) AS i
            )
        END AS expected_check_digit
    FROM normalized
)
SELECT
    raw_orcid, compact_orcid,
    IF(
        REGEXP_CONTAINS(compact_orcid, r'^[0-9]{15}[0-9X]$')
        AND SUBSTR(compact_orcid, 16, 1) = IF(
            expected_check_digit = 10, 'X', CAST(expected_check_digit AS STRING)
        ),
        compact_orcid, NULL
    ) AS validated_orcid
FROM checksummed;
