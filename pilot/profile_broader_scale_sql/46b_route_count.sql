WITH missing AS (
 SELECT COUNTIF(f.ref IS NULL AND r.source IS NULL) AS missing_redirects,
 COUNTIF(f.ref IS NOT NULL AND r.source IS NOT NULL) AS false_retirements
 FROM os_profiles b LEFT JOIN os_final_profiles f USING(ref)
 LEFT JOIN os_retired r ON b.ref=r.source
), new_routes AS (
 SELECT COUNT(*) AS new_sources,COUNT(DISTINCT source) AS unique_sources,
 COUNTIF(reason='established_profile_merge') AS retired_established,
 COUNTIF(reason='fully_attached_provisional') AS retired_provisional FROM os_retired
)
SELECT * FROM missing CROSS JOIN new_routes
