CREATE TEMP TABLE indexed_positions AS
WITH wanted AS (
 SELECT DISTINCT p.ref FROM indexed_postings p JOIN indexed_gate g USING(account) WHERE g.status='score'
)
SELECT c.w,c.k,c.ts,c.ref,c.account,s.y,
 NULLIF(REGEXP_REPLACE(LOWER(TRIM(s.doi)),r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)',''),'') AS doi,
 n.names[SAFE_OFFSET(c.k)] AS name
FROM indexed_corpus c JOIN wanted wanted_ref USING(ref)
JOIN `__SCOPE__` s USING(w,ts) JOIN `__NAMES__` n USING(w)
