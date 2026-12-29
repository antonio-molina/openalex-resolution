CREATE TEMP TABLE p2_raw_aff AS
SELECT p.w,r.updated_date AS ts,
       ARRAY(SELECT AS STRUCT ARRAY(SELECT AS STRUCT i AS ordinal,x.element AS raw
                  FROM UNNEST(a.element.raw_affiliation_strings.list) x WITH OFFSET i ORDER BY i) AS affiliations
             FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k) AS authors
FROM p2_works p JOIN `singular-ally-404614.openalex_sept26.works_raw` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING))
