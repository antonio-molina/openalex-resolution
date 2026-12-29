CREATE TEMP TABLE lm_works AS
SELECT SAFE_CAST(REGEXP_EXTRACT(s.work_id,r'/W([0-9]+)$') AS INT64) AS w,s.source_updated_at AS ts,
 r.publication_year AS year,r.publication_date AS published,
 r.primary_topic.id AS topic,r.primary_topic.subfield.id AS subfield,r.is_retracted AS retracted
FROM `__RELEASE__.work_versions` s JOIN `__RAW__` r ON r.id=s.work_id AND r.updated_date=s.source_updated_at
