SELECT origin_slice_end,COUNT(*) AS profiles,SUM(authorships) AS authorships,
 COUNTIF(profile_state='grouped_on_hold') AS held_profiles,
 SUM(historical_authorships) AS historical_authorships,
 SUM(authorships_2025) AS authorships_2025,SUM(authorships_2026) AS authorships_2026
FROM consolidated_profiles GROUP BY origin_slice_end ORDER BY origin_slice_end
