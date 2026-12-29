SELECT TO_JSON_STRING(STRUCT(f.id,a.profile_ref,a.profile_state,a.reason_code)) AS payload
FROM likely_focal f JOIN `__RELEASE__.authorship_assignments` a
 ON a.work_id=CONCAT('https://openalex.org/W',f.w) AND a.source_updated_at=f.ts AND a.author_offset=f.k
