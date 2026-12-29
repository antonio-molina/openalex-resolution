CREATE TEMP TABLE roles_test AS
WITH versions AS (
 SELECT id,updated_date ts,
 TO_JSON_STRING(STRUCT(corresponding_author_ids.list AS authors,corresponding_institution_ids.list AS institutions)) corr,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT a.element.author_position,a.element.is_corresponding FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k)) role_seq,
 primary_topic.id topic,
 (SELECT COUNTIF(a.element.is_corresponding) FROM UNNEST(authorships.list) a) n_corr
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM trial WHERE copies=2)
), groups_v AS (
 SELECT id,ARRAY_AGG(v ORDER BY ts) z FROM versions v GROUP BY id
)
SELECT id, z[OFFSET(0)].corr!=z[OFFSET(1)].corr corr_changed,
 z[OFFSET(0)].role_seq!=z[OFFSET(1)].role_seq role_changed,
 z[OFFSET(0)].topic IS DISTINCT FROM z[OFFSET(1)].topic topic_changed,
 z[OFFSET(0)].topic IS NOT NULL AND z[OFFSET(1)].topic IS NULL topic_lost,
 z[OFFSET(0)].n_corr>z[OFFSET(1)].n_corr fewer_corr
FROM groups_v
