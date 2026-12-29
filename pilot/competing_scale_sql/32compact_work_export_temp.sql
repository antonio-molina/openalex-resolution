CREATE TEMP TABLE broader_compact_work_export AS
WITH focal_positions AS (
 SELECT w,k FROM broader_memberships
 UNION DISTINCT SELECT w,k FROM broader_contests
), focal AS (
 SELECT p.w,ARRAY_AGG(STRUCT(p.k,b.authors[OFFSET(p.k)].account AS account,
                            a.affiliations[OFFSET(p.k)].raw AS raw) ORDER BY p.k) AS focal_byline
 FROM focal_positions p JOIN broader_bylines b USING(w) JOIN broader_affiliations a USING(w)
 GROUP BY p.w
)
SELECT b.w,TO_JSON_STRING(STRUCT(
 FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',b.ts,'UTC') AS source_updated_at,
 b.doi,b.y AS publication_year,b.sensitive,
 ARRAY(SELECT COALESCE(a.name,'') FROM UNNEST(b.authors) a WITH OFFSET k ORDER BY k) AS full_raw_names,
 f.focal_byline,h.title,CAST(h.publication_date AS STRING) AS publication_date,t.topic,t.topic_name,t.subfield,
 r.alternate_topics,g.historical_sensitive,g.version_guard
)) AS payload
FROM broader_bylines b JOIN broader_headers h USING(w) JOIN broader_primary t USING(w)
JOIN broader_ranked r USING(w) JOIN focal f USING(w) JOIN broader_history g USING(w)
