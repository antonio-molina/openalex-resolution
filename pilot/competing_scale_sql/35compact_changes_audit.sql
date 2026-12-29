SELECT COUNT(*) AS expected,COUNTIF(d.w IS NULL) AS reused,COUNTIF(d.w IS NOT NULL) AS reloaded,
       COUNTIF(IF(d.w IS NULL,p.w IS NULL OR a.payload IS DISTINCT FROM p.payload,
                  a.payload IS DISTINCT FROM d.payload)) AS mismatches
FROM broader_compact_work_export a
LEFT JOIN `__OLD_COMPACT_WORKS__` p USING(w)
LEFT JOIN broader_compact_work_changes d USING(w)
