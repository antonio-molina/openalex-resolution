CREATE TEMP TABLE strings_test AS
WITH seqs AS (
 SELECT id,updated_date ts,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT
    ARRAY(SELECT AS STRUCT i.element.raw_affiliation_string txt FROM UNNEST(a.element.affiliations.list) i WITH OFFSET j ORDER BY j) AS links
    FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k)) AS txt_seq,
 (SELECT COUNTIF(NULLIF(TRIM(i.element.raw_affiliation_string),'') IS NOT NULL)
 FROM UNNEST(authorships.list) a CROSS JOIN UNNEST(a.element.affiliations.list) i) n
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM trial WHERE copies=2)
), g AS (SELECT id,ARRAY_AGG(s ORDER BY ts) z FROM seqs s GROUP BY id)
SELECT id,z[OFFSET(0)].txt_seq!=z[OFFSET(1)].txt_seq txt_changed,z[OFFSET(0)].n>z[OFFSET(1)].n fewer_txt
FROM g
