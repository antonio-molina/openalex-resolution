CREATE TEMP TABLE version_flags AS
WITH rows_v AS (
 SELECT h.id,h.ts,h.latest,h.eligible,h.doi,
 IFNULL(h.flag OR h.kind='retraction',FALSE) sensitive,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT raw_name,raw_orcid FROM UNNEST(b.authors) WITH OFFSET idx ORDER BY idx)) byline_key
 FROM history h JOIN byline b USING(id,ts)
), grouped AS (
 SELECT id,COUNT(*) copies,LOGICAL_OR(sensitive) sensitive,
 ARRAY_AGG(STRUCT(ts,doi,eligible) ORDER BY ts) v,
 COUNT(DISTINCT byline_key)>1 byline_changed
 FROM rows_v GROUP BY id
)
SELECT id,copies,sensitive,byline_changed,
 v[OFFSET(0)].doi IS DISTINCT FROM v[OFFSET(copies-1)].doi
 OR NOT v[OFFSET(0)].eligible AS bibliography_changed
FROM grouped WHERE v[OFFSET(copies-1)].eligible
