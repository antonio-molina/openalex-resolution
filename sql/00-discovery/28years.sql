WITH groups_by_id AS (
 SELECT id,COUNT(DISTINCT EXTRACT(YEAR FROM publicationDate)) years_n,
 COUNTIF(EXTRACT(YEAR FROM publicationDate)=2026) latest,COUNT(*) copies
 FROM `singular-ally-404614.openalex_sept26.works`
 WHERE publicationDate BETWEEN '2014-01-01' AND '2026-12-31'
 GROUP BY id
)
SELECT COUNT(*) ids,COUNTIF(years_n>1) across_years,COUNTIF(years_n>1 AND latest>0) also_2026,
 COUNTIF(copies>1) repeated_ids,MAX(copies) max_copies,
 COUNTIF(latest>0 AND years_n>1 AND m=1 AND different_date=0 AND other_year=0) subset_across_years
FROM groups_by_id LEFT JOIN raw_keys ON work_id=id
