CREATE TEMP TABLE aff_fields AS
SELECT id,updated_date ts,
 ARRAY(SELECT AS STRUCT a.element.raw_affiliation_strings.list affs FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k) items
FROM `singular-ally-404614.openalex_sept26.works_raw`
WHERE id IN (SELECT id FROM trial WHERE copies=2)
