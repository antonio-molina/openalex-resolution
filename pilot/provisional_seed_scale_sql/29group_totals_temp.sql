CREATE TEMP TABLE scale_group_totals AS
SELECT profile_ref,COUNT(*) AS authorships,COUNT(DISTINCT w) AS works,
 COUNTIF(doi IS NOT NULL)-COUNT(DISTINCT doi) AS doi_collisions,
 MIN(y) AS first_year,MAX(y) AS last_year,COUNTIF(y<=2024) AS historical_authorships,
 COUNTIF(y=2025) AS authorships_2025,COUNTIF(y=2026) AS authorships_2026,
 COUNT(DISTINCT account) AS account_count,MAX(account) AS reported_orcid,COUNTIF(guarded) AS guarded
FROM scale_members GROUP BY profile_ref
