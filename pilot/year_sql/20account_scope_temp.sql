CREATE TEMP TABLE account_positions AS
SELECT u.*, REGEXP_REPLACE(LOWER(TRIM(h.doi)),r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)','') AS doi, h.n AS byline_count, v.copies,v.sensitive,v.byline_changed,v.bibliography_changed
FROM universe u
JOIN account_dictionary a USING(compact)
JOIN history h USING(id,ts)
JOIN version_flags v USING(id)
