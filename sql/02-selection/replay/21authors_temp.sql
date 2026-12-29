CREATE TEMP TABLE author_delta AS
WITH lists AS (
 SELECT id,updated_date ts,
 ARRAY(SELECT AS STRUCT a.element.raw_author_name nm,a.element.raw_orcid oc,a.element.author.id seed
       FROM UNNEST(authorships.list) a WITH OFFSET i ORDER BY i) items
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM ordered_raw WHERE copies=2 AND (first_ok OR last_ok))
), signatures AS (
 SELECT id,ts, ARRAY_LENGTH(items) n,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT nm,oc FROM UNNEST(items) WITH OFFSET i ORDER BY i)) raw_seq,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT nm,oc FROM UNNEST(items) ORDER BY nm,oc)) raw_bag,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT seed FROM UNNEST(items) WITH OFFSET i ORDER BY i)) seed_seq,
 (SELECT COUNTIF(NULLIF(TRIM(oc),'') IS NOT NULL) FROM UNNEST(items)) orcids,
 (SELECT COUNTIF(NULLIF(TRIM(nm),'') IS NOT NULL) FROM UNNEST(items)) names
 FROM lists
), grouped AS (
 SELECT id,ARRAY_AGG(s ORDER BY ts) AS versions FROM signatures s GROUP BY id
), v AS (
 SELECT id, versions[OFFSET(0)] a,versions[OFFSET(1)] b FROM grouped
)
SELECT id,a.n n_old,b.n n_new,a.raw_seq!=b.raw_seq raw_changed,a.raw_bag!=b.raw_bag bag_changed,
 a.seed_seq!=b.seed_seq seed_changed,b.orcids-a.orcids orcid_delta,b.names-a.names name_delta
FROM v
