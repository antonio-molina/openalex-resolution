CREATE TEMP TABLE p2_history_byline AS
SELECT p.w,LOGICAL_OR(IFNULL(r.type='retraction' OR r.is_retracted,FALSE)) AS sensitive,
        COUNT(DISTINCT TO_JSON_STRING(STRUCT(r.doi,r.type,r.publication_date,
              ARRAY(SELECT AS STRUCT a.element.raw_author_name AS name,a.element.raw_orcid AS account
                    FROM UNNEST(r.authorships.list) a WITH OFFSET k ORDER BY k))))>1 AS byline_or_metadata_changed
 FROM p2_works p JOIN `singular-ally-404614.openalex_sept26.works_raw` r
   ON r.id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING))
 GROUP BY p.w
