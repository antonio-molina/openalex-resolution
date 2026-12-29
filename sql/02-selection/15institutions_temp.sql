CREATE TEMP TABLE inst_test AS
WITH seqs AS (
 SELECT id,updated_date ts,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT
    ARRAY(SELECT AS STRUCT i.element.id FROM UNNEST(a.element.institutions.list) i WITH OFFSET j ORDER BY j) AS institutions
    FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k)) AS ids_seq
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM trial WHERE copies=2)
)
SELECT id,COUNT(DISTINCT ids_seq)>1 inst_changed,COUNT(*) versions,MIN(ts) lo,MAX(ts) hi
FROM seqs GROUP BY id
