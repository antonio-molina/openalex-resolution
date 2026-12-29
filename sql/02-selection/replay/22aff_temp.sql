CREATE TEMP TABLE aff_delta AS
WITH lists AS (
 SELECT id,updated_date ts,
 ARRAY(SELECT AS STRUCT a.element.raw_affiliation_strings.list affs FROM UNNEST(authorships.list) a WITH OFFSET i ORDER BY i) items
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM ordered_raw WHERE copies=2 AND (first_ok OR last_ok))
), grouped AS (
 SELECT id,ARRAY_AGG(STRUCT(TO_JSON_STRING(items) AS seq,
   (SELECT COUNTIF(EXISTS(SELECT 1 FROM UNNEST(t.affs) u WHERE NULLIF(TRIM(u.element),'') IS NOT NULL)) FROM UNNEST(items) t) AS covered)
 ORDER BY ts) v FROM lists GROUP BY id
)
SELECT id,v[OFFSET(0)].seq!=v[OFFSET(1)].seq aff_changed,v[OFFSET(1)].covered-v[OFFSET(0)].covered aff_delta_count
FROM grouped
