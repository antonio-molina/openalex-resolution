SELECT COUNT(*) AS positions,
       COUNTIF(a.profile_ref IS DISTINCT FROM b.profile_ref OR a.profile_state IS DISTINCT FROM 'unresolved'
               OR a.reason_code IS DISTINCT FROM b.reason_code OR a.explanation IS DISTINCT FROM b.explanation
               OR TO_JSON_STRING(a.evidence) IS DISTINCT FROM TO_JSON_STRING(b.evidence)) AS mismatches
FROM `__BASE__.authorship_assignments` b LEFT JOIN `__DEST__.authorship_assignments` a
USING(work_id,source_updated_at,author_offset)
WHERE b.work_id=CONCAT('https://openalex.org/W',CAST(__DECLINED_WORK__ AS STRING))
  AND b.author_offset=__DECLINED_OFFSET__ AND b.source_updated_at=TIMESTAMP('__DECLINED_TIMESTAMP__')
