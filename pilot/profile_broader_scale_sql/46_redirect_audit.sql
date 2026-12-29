WITH inherited AS (
 SELECT 'published' AS generation,d.previous_ref AS source,COALESCE(a.target,d.profile_ref) AS target
 FROM `__PUBLISHED__` d LEFT JOIN `__CONVERGENCE__` a ON a.source=d.profile_ref
 UNION ALL SELECT 'convergence',source,target FROM `__CONVERGENCE__`
), after_outward AS (
 SELECT i.generation,i.source,COALESCE(m.target,i.target) AS target
 FROM inherited i LEFT JOIN `__OUTWARD_RETIRED__` m ON m.source=i.target
 UNION ALL SELECT 'outward',source,target FROM `__OUTWARD_RETIRED__`
), after_adaptive AS (
 SELECT i.generation,i.source,COALESCE(m.target,i.target) AS target
 FROM after_outward i LEFT JOIN `__MAP__` m ON m.source=i.target
 UNION ALL SELECT 'adaptive',source,target FROM `__MAP__`
), recorded AS (
 SELECT i.generation,COUNT(*) AS sources,COUNTIF(o.ref IS NULL) AS absent_before,
   COUNTIF(p.ref IS NULL) AS absent_after,COUNTIF(r.source IS NOT NULL) AS repointed,
   COUNTIF(o.ref IS NULL AND (s.source IS NOT NULL OR r.source IS NOT NULL)) AS legacy_mapping_changed,
   COUNTIF(s.source IS NOT NULL) AS reused_existing_source
 FROM after_adaptive i LEFT JOIN os_profiles o ON o.ref=i.target
 LEFT JOIN os_retired r ON r.source=i.target LEFT JOIN os_final_profiles p ON p.ref=COALESCE(r.target,i.target)
 LEFT JOIN os_retired s ON s.source=i.source GROUP BY generation
), new_routes AS (
 SELECT 'broader' AS generation,COUNT(*) AS sources,0 AS absent_before,
  COUNTIF(f.ref IS NULL) AS absent_after,0 AS repointed,0 AS legacy_mapping_changed,
  COUNTIF(s.ref IS NOT NULL OR d.source=d.target) AS reused_existing_source
 FROM os_retired d LEFT JOIN os_final_profiles f ON f.ref=d.target LEFT JOIN os_final_profiles s ON s.ref=d.source
)
SELECT * FROM recorded UNION ALL SELECT * FROM new_routes ORDER BY generation
