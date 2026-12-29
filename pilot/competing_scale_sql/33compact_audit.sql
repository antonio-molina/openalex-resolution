SELECT (SELECT COUNT(*) FROM broader_compact_work_export) AS exported,
       (SELECT COUNT(*) FROM broader_work_export) AS original,
       (SELECT COUNT(*) FROM broader_work_keys) AS expected
