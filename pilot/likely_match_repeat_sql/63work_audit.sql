SELECT COUNT(*) AS scoped_works,COUNT(DISTINCT w) AS unique_work_ids,COUNTIF(ts IS NULL) AS missing_versions
FROM lm_works
