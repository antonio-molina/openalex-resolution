WITH reviewed AS (
 SELECT k.work_num,k.authorships,r.id AS raw_match,w.work_id AS consolidated_match,
 IFNULL((__IMPORTER_WHERE__),FALSE) AS eligible,
 IFNULL(r.type IN ('article','review') AND r.publication_date>='2014-01-01'
  AND r.primary_location.source.type!='repository' AND r.doi IS NOT NULL AND r.is_paratext IS FALSE,FALSE) AS article_review,
 IFNULL(r.type='retraction' AND r.doi IS NOT NULL,FALSE) AS retraction_notice,
 r.authors_count,LENGTH(w.dispositions) AS released_authorships
 FROM `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.work_decisions` k
 LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.work_versions` w
  ON w.work_id=CONCAT('https://openalex.org/W',CAST(k.work_num AS STRING))
  AND w.source_updated_at=k.source_updated_at
 LEFT JOIN `singular-ally-404614.openalex_sept26.works_raw` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(k.work_num AS STRING))
  AND r.updated_date=k.source_updated_at
)
SELECT COUNT(*) AS works,COUNT(DISTINCT work_num) AS distinct_works,SUM(authorships) AS authorships,
 COUNTIF(eligible AND article_review) AS ordinary_works,
 COUNTIF(eligible AND retraction_notice) AS retraction_works,
 COUNTIF(eligible AND NOT (article_review OR retraction_notice)) AS doi_only_works,
 COUNTIF(NOT eligible OR raw_match IS NULL OR consolidated_match IS NULL
  OR authors_count IS DISTINCT FROM authorships OR released_authorships IS DISTINCT FROM authorships) AS errors
FROM reviewed
