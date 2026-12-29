WITH matched AS (
 SELECT w.work_id,ANY_VALUE(w.source_updated_at) selected_ts,ANY_VALUE(LENGTH(w.dispositions)) count_positions,
 MAX(r.updated_date) latest,
 COUNTIF(r.updated_date=w.source_updated_at) matching,
 COUNTIF(r.updated_date=w.source_updated_at AND (
   r.authors_count IS DISTINCT FROM LENGTH(w.dispositions)
    OR NOT IFNULL(r.publication_date BETWEEN '2014-01-01' AND '2024-12-31' AND r.doi IS NOT NULL AND
       (r.type='retraction' OR (r.type IN ('article','review') AND r.primary_location.source.type!='repository'
          AND r.is_paratext IS FALSE)),FALSE))) wrong_evidence
 FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.work_versions` w
 LEFT JOIN `singular-ally-404614.openalex_sept26.works_raw` r ON r.id=w.work_id
 GROUP BY w.work_id
)
SELECT COUNT(*) works,SUM(count_positions) positions,
 COUNTIF(matching!=1 OR selected_ts IS DISTINCT FROM latest OR wrong_evidence!=0) AS errors
FROM matched
