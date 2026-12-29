CREATE TEMP TABLE m_aff_versions AS
SELECT p.w,r.updated_date AS ts,
       ARRAY(SELECT AS STRUCT ARRAY(SELECT AS STRUCT k AS ordinal,x.element AS raw FROM UNNEST(a.element.raw_affiliation_strings.list) x
             WITH OFFSET k ORDER BY k) AS strings
             FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k) AS authors
FROM m_pair_works p JOIN `singular-ally-404614.openalex_sept26.works_raw` r
  ON r.id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING))
