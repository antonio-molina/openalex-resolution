CREATE TEMP TABLE p2_version_guards AS
WITH a AS (
 SELECT w,COUNT(DISTINCT TO_JSON_STRING(authors))>1 AS affiliations_changed
 FROM p2_raw_aff GROUP BY w
)
SELECT b.w,b.sensitive,b.byline_or_metadata_changed,a.affiliations_changed
FROM p2_history_byline b JOIN a USING(w)
WHERE b.sensitive OR b.byline_or_metadata_changed OR a.affiliations_changed
