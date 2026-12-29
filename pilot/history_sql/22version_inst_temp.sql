CREATE TEMP TABLE version_inst AS
WITH projected AS (
 SELECT id,updated_date ts,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT
    ARRAY(SELECT AS STRUCT i.element.id FROM UNNEST(a.element.institutions.list) i WITH OFFSET j ORDER BY j) AS institutions
    FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k)) seq
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM version_flags WHERE copies=2 AND id IN (SELECT id FROM account_positions))
)
SELECT id,COUNT(*) copies,COUNT(DISTINCT seq)>1 inst_changed FROM projected GROUP BY id
