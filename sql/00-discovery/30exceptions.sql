WITH scoped AS (
 SELECT w.id, w.type,w.is_retracted,
 CASE WHEN r.m IS NULL THEN 'missing'
 WHEN r.m>1 THEN 'duplicate'
 WHEN r.different_date>0 OR r.other_year>0 THEN 'date'
 ELSE 'subset' END AS scope_group,
 IFNULL(w.type IN ('article','review') AND w.doi IS NOT NULL AND w.source.sourceType!='repository' AND w.isParatext IS FALSE,FALSE)
 OR IFNULL(w.type='retraction' AND w.doi IS NOT NULL,FALSE) direct_branch,
 ARRAY_LENGTH(w.authorships) positions,
 EXISTS(SELECT 1 FROM UNNEST(w.authorships) a WHERE a.openAlexId IS NOT NULL) has_assignment
 FROM `singular-ally-404614.openalex_sept26.works` w LEFT JOIN raw_keys r ON r.work_id=w.id
 WHERE w.publicationDate BETWEEN '2026-01-01' AND '2026-12-31'
)
SELECT scope_group, COUNT(*) rows_n, COUNT(DISTINCT id) ids,
 COUNTIF(NOT direct_branch) outside_direct,COUNTIF(type='retraction') notices,
 COUNTIF(is_retracted AND type!='retraction') flagged_non_notice,
 COUNTIF(positions=0) empty_arrays,SUM(positions) listed_positions,COUNTIF(has_assignment) with_assignment
FROM scoped GROUP BY scope_group ORDER BY scope_group
