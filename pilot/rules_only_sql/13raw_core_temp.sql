CREATE TEMP TABLE raw_core AS
SELECT s.w, s.y, s.n, ARRAY(
 SELECT AS STRUCT x.element.raw_author_name AS name,x.element.raw_orcid AS account,
  IFNULL(SAFE_CAST(REGEXP_EXTRACT(x.element.author.id,r'/A([0-9]+)$') AS INT64),0) AS seed
 FROM UNNEST(r.authorships.list) x WITH OFFSET off ORDER BY off) AS authors
FROM work_scope s JOIN `singular-ally-404614.openalex_sept26.works_raw` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AND r.updated_date=s.ts
