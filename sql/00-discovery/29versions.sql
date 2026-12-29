WITH versions AS (
 SELECT work_id,COUNT(DISTINCT updated_date) updates,COUNT(DISTINCT created_date) creations,
 COUNT(DISTINCT is_xpac) xpac_flags,COUNTIF(updated_date IS NULL) missing,
 MIN(updated_date) older,MAX(updated_date) newer
 FROM raw_keys JOIN `singular-ally-404614.openalex_sept26.works_raw` ON work_id=id
 WHERE m=2 GROUP BY work_id
)
SELECT updates,creations,xpac_flags,missing,COUNT(*) ids,MIN(older) earliest,MAX(newer) latest,
 APPROX_QUANTILES(TIMESTAMP_DIFF(newer,older,DAY),100)[SAFE_OFFSET(50)] median_gap_days
FROM versions GROUP BY updates,creations,xpac_flags,missing ORDER BY ids DESC
