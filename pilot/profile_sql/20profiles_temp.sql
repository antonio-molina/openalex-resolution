CREATE TEMP TABLE profile_review AS
SELECT p.ref AS profile_ref,a.aliases[OFFSET(0)].name AS canonical_name,
 CONCAT(SUBSTR(p.compact,1,4),'-',SUBSTR(p.compact,5,4),'-',
 SUBSTR(p.compact,9,4),'-',SUBSTR(p.compact,13,4)) AS orcid,
 IF(h.ref IS NULL,'grouped','grouped_on_hold') AS profile_state,
 p.origin_slice_end,p.works,p.authorships,p.first_year,p.last_year,
 p.historical_authorships,p.authorships_2025,p.authorships_2026,
 TO_JSON_STRING(p.by_year) AS by_year_json,TO_JSON_STRING(a.aliases) AS aliases_json
FROM profile_counts p JOIN profile_aliases a USING(ref) LEFT JOIN hold_flags h USING(ref)
