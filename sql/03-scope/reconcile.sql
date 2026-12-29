WITH raw_versions AS (
  SELECT id, updated_date, publication_date, authors_count, type, doi, is_paratext,
         primary_location.source.type AS source_type,
         IFNULL((__IMPORTER_WHERE__), FALSE) AS importer_eligible,
         IFNULL(type IN ('article', 'review')
           AND publication_date >= DATE '2014-01-01'
           AND primary_location.source.type != 'repository'
           AND doi IS NOT NULL AND is_paratext IS FALSE, FALSE) AS direct_article,
         IFNULL(type = 'retraction' AND doi IS NOT NULL, FALSE) AS direct_notice
  FROM `singular-ally-404614.openalex_sept26.works_raw`
),
raw_with_scope AS (
  SELECT *, IFNULL(publication_date BETWEEN DATE '2014-01-01' AND DATE '2026-12-31', FALSE)
         AS project_date
  FROM raw_versions
),
history AS (
  SELECT id,
         COUNT(*) AS versions,
         COUNTIF(importer_eligible AND project_date) AS scoped_eligible_versions,
         COUNTIF(updated_date IS NULL) AS missing_timestamps,
         ARRAY_AGG(STRUCT(updated_date, publication_date, authors_count, type, source_type,
                          is_paratext, importer_eligible, project_date, direct_article, direct_notice)
                   ORDER BY updated_date DESC LIMIT 2) AS newest
  FROM raw_with_scope
  GROUP BY id
  HAVING COUNTIF(importer_eligible) > 0
),
released AS (
  SELECT work_id, COUNT(*) AS released_rows, MIN(source_updated_at) AS released_timestamp,
         SUM(LENGTH(dispositions)) AS released_positions
  FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.work_versions`
  GROUP BY work_id
),
comparison AS (
  SELECT COALESCE(h.id, r.work_id) AS work_id, newest[SAFE_OFFSET(0)] AS latest_version,
         h.versions, h.scoped_eligible_versions, r.released_rows, r.released_positions,
         CASE
           WHEN h.versions IS NULL THEN 'released_only_no_importer_eligible_raw_version'
           WHEN h.id IS NULL OR NOT REGEXP_CONTAINS(h.id, r'^https://openalex.org/W[0-9]+$')
             THEN 'invalid_raw_work_key'
           WHEN h.missing_timestamps > 0 THEN 'hold_missing_version_timestamp'
           WHEN newest[SAFE_OFFSET(0)].updated_date = newest[SAFE_OFFSET(1)].updated_date
             THEN 'hold_tied_latest_version_timestamp'
           WHEN NOT newest[OFFSET(0)].importer_eligible THEN 'latest_fails_importer_where'
           WHEN NOT newest[OFFSET(0)].project_date THEN 'latest_passes_importer_outside_project_dates'
           WHEN r.released_rows IS NULL THEN 'eligible_latest_missing_from_release'
           WHEN r.released_rows != 1 THEN 'duplicate_release_key'
           WHEN newest[OFFSET(0)].updated_date IS DISTINCT FROM r.released_timestamp
             THEN 'eligible_latest_differs_from_released_version'
           WHEN newest[OFFSET(0)].authors_count IS DISTINCT FROM r.released_positions
             THEN 'released_byline_count_differs'
           ELSE 'eligible_latest_already_released'
         END AS status
  FROM history h
  FULL OUTER JOIN released r ON h.id = r.work_id
),
classified AS (
  SELECT *,
         CASE WHEN status IN ('hold_missing_version_timestamp', 'hold_tied_latest_version_timestamp')
                OR NOT latest_version.importer_eligible THEN NULL
              WHEN latest_version.direct_article THEN 'ordinary_article_or_review'
              WHEN latest_version.direct_notice THEN 'retraction_notice'
              WHEN latest_version.importer_eligible THEN 'indexed_doi_only'
         END AS eligibility_branch,
         IF(STARTS_WITH(status, 'hold_'), NULL, EXTRACT(YEAR FROM latest_version.publication_date)) AS latest_year
  FROM comparison
)
SELECT status, eligibility_branch, latest_year,
       IF(status = 'eligible_latest_missing_from_release', latest_version.type, NULL) AS missing_work_type,
       IF(status = 'eligible_latest_missing_from_release', latest_version.source_type, NULL) AS missing_source_type,
       IF(status = 'eligible_latest_missing_from_release', latest_version.is_paratext, NULL) AS missing_paratext,
       COUNT(*) AS work_keys, COUNTIF(work_id IS NULL) AS null_key_groups,
       COUNTIF(released_rows IS NOT NULL) AS released_work_keys,
       SUM(IFNULL(released_rows, 0)) AS prior_release_rows,
       SUM(IFNULL(released_positions, 0)) AS prior_release_positions,
       COUNTIF(scoped_eligible_versions > 0) AS has_importer_eligible_version_in_project_dates,
       CASE WHEN NOT STARTS_WITH(status, 'hold_') THEN SUM(latest_version.authors_count) END AS latest_authors_count,
       CASE WHEN NOT STARTS_WITH(status, 'hold_') THEN COUNTIF(latest_version.authors_count IS NULL) END
         AS missing_latest_authors_count
FROM classified
GROUP BY status, eligibility_branch, latest_year, missing_work_type, missing_source_type, missing_paratext
ORDER BY status, eligibility_branch, latest_year, missing_work_type, missing_source_type, missing_paratext
