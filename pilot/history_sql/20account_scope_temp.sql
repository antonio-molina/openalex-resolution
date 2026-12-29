CREATE TEMP TABLE account_positions AS
SELECT u.id,u.ts,u.k,u.block,u.compact, REGEXP_REPLACE(LOWER(TRIM(h.doi)),r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)','') AS doi,  v.copies,v.sensitive,v.byline_changed,v.bibliography_changed
FROM universe u
JOIN account_dictionary a USING(compact)
JOIN history h USING(id,ts)
JOIN version_flags v USING(id)
