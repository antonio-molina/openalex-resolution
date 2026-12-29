CREATE TEMP TABLE prior_accounts AS
SELECT p.release_year,p.id,p.ts,p.k,p.block,p.compact,REGEXP_REPLACE(LOWER(TRIM(d.doi)),r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)','') AS doi,p.code,p.published_ref
FROM prior_positions p JOIN account_dictionary USING(compact)
JOIN prior_doi d USING(id,ts)
