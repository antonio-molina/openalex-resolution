CREATE TEMP TABLE xid_affiliation_strings AS
SELECT DISTINCT text AS raw
FROM `__AFFILIATIONS__` a,UNNEST(a.affiliations) position,UNNEST(position.raw) text
WHERE NULLIF(TRIM(text),'') IS NOT NULL
