CREATE TEMP TABLE broader_work_export AS
SELECT b.w,TO_JSON_STRING(STRUCT(
 FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',b.ts,'UTC') AS source_updated_at,
 b.doi,b.y AS publication_year,b.sensitive,
 ARRAY(SELECT COALESCE(a.name,'') FROM UNNEST(b.authors) a WITH OFFSET k ORDER BY k) AS full_raw_names,
 ARRAY(SELECT COALESCE(a.account,'') FROM UNNEST(b.authors) a WITH OFFSET k ORDER BY k) AS raw_accounts,
 f.affiliations,h.title,CAST(h.publication_date AS STRING) AS publication_date,t.topic,t.topic_name,t.subfield,
 r.alternate_topics,g.historical_sensitive,g.version_guard
)) AS payload
FROM broader_bylines b JOIN broader_headers h USING(w) JOIN broader_primary t USING(w)
JOIN broader_ranked r USING(w) JOIN broader_affiliations f USING(w) JOIN broader_history g USING(w)
