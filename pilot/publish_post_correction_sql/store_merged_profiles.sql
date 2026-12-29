WITH yearly AS (
 SELECT profile_ref,y,COUNT(*) AS n FROM `__DEST__.merged_profile_history` GROUP BY profile_ref,y
), totals AS (
 SELECT profile_ref,SUM(n) AS n,MIN(y) AS first_year,MAX(y) AS last_year,
 SUM(IF(y<2025,n,0)) AS historical,SUM(IF(y=2025,n,0)) AS in_2025,SUM(IF(y=2026,n,0)) AS in_2026,
 TO_JSON_STRING(ARRAY_AGG(STRUCT(y AS year,n AS works,n AS authorships) ORDER BY y)) AS by_year_json
 FROM yearly GROUP BY profile_ref
), aliases AS (
 SELECT profile_ref,TO_JSON_STRING(ARRAY_AGG(STRUCT(raw_name AS name,n AS authorships,last_year)
     ORDER BY n DESC,last_year DESC,raw_name)) AS aliases_json,
 ARRAY_AGG(raw_name ORDER BY n DESC,last_year DESC,raw_name LIMIT 1)[OFFSET(0)] AS display_name
 FROM (SELECT profile_ref,raw_name,COUNT(*) AS n,MAX(y) AS last_year FROM `__DEST__.merged_profile_history`
       WHERE raw_name IS NOT NULL GROUP BY profile_ref,raw_name) GROUP BY profile_ref
)
SELECT d.profile_ref,COALESCE(g.canonical_name,a.display_name,d.canonical_name) AS canonical_name,
 g.orcid,'grouped' AS profile_state,COALESCE(g.origin_slice_end,GREATEST(t.first_year,2024)) AS origin_slice_end,
 t.n AS works,t.n AS authorships,t.first_year,t.last_year,t.historical AS historical_authorships,
 t.in_2025 AS authorships_2025,t.in_2026 AS authorships_2026,t.by_year_json,
 COALESCE(a.aliases_json,'[]') AS aliases_json,'active' AS replay_review_state
FROM `__DEST__.profile_merge_totals` d JOIN totals t USING(profile_ref)
LEFT JOIN aliases a USING(profile_ref) LEFT JOIN `__BASE__.group_profiles` g ON g.profile_ref=d.profile_ref
