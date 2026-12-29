WITH raw AS (
  SELECT id,updated_date,authors_count,publication_date,
         primary_location.source.type AS source_type,
         IFNULL((__IMPORTER_WHERE__),FALSE) AS eligible
  FROM `__WORK__`
  WHERE REGEXP_CONTAINS(id,r'^https://openalex.org/W[0-9]+$')
), ranked AS (
  SELECT *,COUNTIF(source_type='journal') OVER(PARTITION BY id)>0 AS has_journal,
         COUNT(*) OVER(PARTITION BY id,updated_date) AS timestamp_rows,
         MAX(updated_date) OVER(PARTITION BY id) AS latest_timestamp,
         LOGICAL_OR(eligible) OVER(PARTITION BY id) AS ever_eligible
  FROM raw
), selected AS (
  SELECT id,updated_date,authors_count,publication_date,source_type,eligible,latest_timestamp,timestamp_rows
  FROM ranked
  WHERE ever_eligible AND NOT IFNULL(has_journal AND source_type='repository',FALSE)
  QUALIFY RANK() OVER(PARTITION BY id ORDER BY updated_date DESC)=1
), choice AS (
  SELECT id,ANY_VALUE(STRUCT(updated_date,authors_count,publication_date,source_type,eligible,latest_timestamp)) AS v,
         LOGICAL_OR(timestamp_rows>1 OR updated_date IS NULL) AS ambiguous
  FROM selected GROUP BY id
), prior AS (
  SELECT w.work_id,w.source_updated_at,a.bylines
  FROM `__BASE__.work_versions` w
  LEFT JOIN (SELECT work_id,source_updated_at,COUNT(*) AS bylines
             FROM `__BASE__.authorship_assignments` GROUP BY work_id,source_updated_at) a
  USING(work_id,source_updated_at)
), comparable AS (
  SELECT v,ambiguous,p.work_id,p.source_updated_at,p.bylines,
         IFNULL(v.eligible AND v.publication_date BETWEEN DATE '2014-01-01' AND DATE '2026-12-31',FALSE) AS in_scope
  FROM choice c FULL OUTER JOIN prior p ON p.work_id=c.id
)
SELECT CASE WHEN ambiguous THEN 'ambiguous_source_key'
            WHEN in_scope AND work_id IS NULL THEN 'newly_in_scope'
            WHEN NOT in_scope AND work_id IS NOT NULL THEN 'outside_revised_scope'
            WHEN in_scope AND v.updated_date IS DISTINCT FROM source_updated_at THEN 'different_selected_version'
            WHEN in_scope THEN 'same_selected_version'
            ELSE 'outside_both' END AS status,
       COUNT(*) AS works,SUM(COALESCE(bylines,0)) AS prior_bylines,
       SUM(IF(in_scope AND NOT ambiguous,COALESCE(v.authors_count,0),0)) AS selected_bylines,
       COUNTIF(in_scope AND NOT ambiguous AND v.updated_date<v.latest_timestamp) AS older_preferred_versions
FROM comparable GROUP BY status ORDER BY status
