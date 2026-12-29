CREATE TEMP TABLE links_test AS
WITH seqs AS (
 SELECT id,updated_date ts,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT
    ARRAY(SELECT AS STRUCT i.element.institution_ids.list ids FROM UNNEST(a.element.affiliations.list) i WITH OFFSET j ORDER BY j) AS links
    FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k)) AS links_seq,
 (SELECT COUNTIF(NULLIF(TRIM(u.element),'') IS NOT NULL)
 FROM UNNEST(authorships.list) a CROSS JOIN UNNEST(a.element.affiliations.list) i CROSS JOIN UNNEST(i.element.institution_ids.list) u) n
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM trial WHERE copies=2)
), g AS (SELECT id,ARRAY_AGG(s ORDER BY ts) z FROM seqs s GROUP BY id)
SELECT id,z[OFFSET(0)].links_seq!=z[OFFSET(1)].links_seq links_changed,z[OFFSET(0)].n>z[OFFSET(1)].n fewer_links
FROM g
