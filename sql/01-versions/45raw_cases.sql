WITH examples AS (
 SELECT id,first_v.ts older,last_v.ts newer,first_v.src old_src,last_v.src new_src,
 first_v.sid old_source,last_v.sid new_source,first_v.kind old_kind,last_v.kind new_kind,
 first_v.reason old_reason,last_v.reason new_reason,
 CASE WHEN first_v.src='repository' AND last_v.src='journal' THEN 'repository_to_journal'
 WHEN first_v.src='journal' AND last_v.src='repository' THEN 'journal_to_repository'
 WHEN first_v.sid=last_v.sid AND first_v.src='journal' AND last_v.src='journal' AND first_ok AND NOT last_ok THEN 'lost_direct'
 WHEN first_v.sid=last_v.sid AND first_v.src='journal' AND last_v.src='journal' AND first_ok AND last_ok THEN 'same_journal'
 ELSE 'other' END category
 FROM ordered_raw WHERE copies=2 AND (first_ok OR last_ok)
)
SELECT * FROM examples QUALIFY ROW_NUMBER() OVER(PARTITION BY category ORDER BY FARM_FINGERPRINT(id),id)<=5
ORDER BY category,id
