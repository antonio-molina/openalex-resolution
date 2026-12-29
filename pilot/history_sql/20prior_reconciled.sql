WITH counts AS (
 SELECT release_year,id,ts,COUNT(*) n,COUNTIF(code='P') new_positions,COUNTIF(code='X') reused_positions
 FROM prior_positions GROUP BY release_year,id,ts
), keyed AS (
 SELECT w.release_year,COUNT(*) works,COUNT(DISTINCT w.work_id) distinct_works,
 SUM(IFNULL(c.n,0)) positions,SUM(IFNULL(c.new_positions,0)) new_positions,SUM(IFNULL(c.reused_positions,0)) reused_positions,
 COUNTIF(d.id IS NULL OR IFNULL(c.n,0)!=LENGTH(w.dispositions)) AS errors
 FROM published_work w LEFT JOIN counts c
 ON w.release_year=c.release_year AND w.work_id=c.id AND w.source_updated_at=c.ts
 LEFT JOIN prior_doi d ON w.work_id=d.id AND w.source_updated_at=d.ts
 GROUP BY w.release_year
), refs AS (
 SELECT release_year,COUNTIF(code='P') new_positions,COUNTIF(code='X') reused_positions,
 COUNT(DISTINCT IF(code='P',published_ref,NULL)) new_groups,
 COUNT(DISTINCT IF(code='X',published_ref,NULL)) reused_groups,
 COUNTIF(code IN ('P','X') AND published_ref IS DISTINCT FROM
   UPPER(TO_HEX(SHA256(TO_JSON_STRING(STRUCT('orcid-name-v2' AS policy,compact,block)))))) errors
 FROM prior_accounts GROUP BY release_year
), work_checks AS (
 SELECT (SELECT COUNT(*) FROM published_work)
  -(SELECT COUNT(DISTINCT work_id) FROM published_work) overlaps,
  (SELECT COUNT(*) FROM prior_doi) source_rows,
  (SELECT COUNT(*) FROM version_flags v JOIN prior_doi d USING(id)) older_overlaps
)
SELECT k.release_year,k.works,k.positions,r.new_groups,r.reused_groups,k.new_positions,k.reused_positions,
 k.errors+r.errors+ABS(k.works-k.distinct_works)+ABS(k.new_positions-r.new_positions)
 +ABS(k.reused_positions-r.reused_positions)+w.overlaps+w.older_overlaps
 +ABS(w.source_rows-(SELECT COUNT(*) FROM published_work)) AS errors
FROM keyed k JOIN refs r USING(release_year) CROSS JOIN work_checks w ORDER BY release_year
