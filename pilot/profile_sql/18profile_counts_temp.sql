CREATE TEMP TABLE profile_counts AS
WITH annual AS (
 SELECT ref,publication_year,COUNT(*) AS authorships,COUNT(DISTINCT work_id) AS works
 FROM group_evidence GROUP BY ref,publication_year
), exact AS (
 SELECT ref,MIN(compact) AS compact,MIN(full_name) AS full_name,COUNT(DISTINCT compact) AS orcids,
 COUNT(DISTINCT full_name) AS normalized_names,COUNTIF(compact IS NULL OR full_name IS NULL) AS missing,
 COUNT(*) AS authorships,COUNT(DISTINCT work_id) AS works,
 COUNTIF(slice_end=2024) AS historical_authorships,COUNTIF(slice_end=2025) AS authorships_2025,
 COUNTIF(slice_end=2026) AS authorships_2026,
 MAX(IF(code='P',slice_end,NULL)) AS origin_slice_end,COUNT(DISTINCT IF(code='P',slice_end,NULL)) AS origins,
 COUNTIF(code='W') AS matched_to_2025,COUNTIF(code='X') AS matched_to_2026
 FROM group_evidence GROUP BY ref
)
SELECT e.*,a.first_year,a.last_year,a.by_year
FROM exact e JOIN (
 SELECT ref,MIN(publication_year) AS first_year,MAX(publication_year) AS last_year,
 ARRAY_AGG(STRUCT( publication_year AS year,works,authorships) ORDER BY publication_year) AS by_year
 FROM annual GROUP BY ref
) a USING(ref)
