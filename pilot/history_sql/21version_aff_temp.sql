CREATE TEMP TABLE version_aff AS
WITH projected AS (
 SELECT id,updated_date ts,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT a.element.raw_affiliation_strings.list AS strings
 FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k)) seq
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM version_flags WHERE copies=2 AND id IN (SELECT id FROM account_positions))
)
SELECT id,COUNT(*) copies,COUNT(DISTINCT seq)>1 aff_changed FROM projected GROUP BY id
