SELECT COUNT(*) AS positions,COUNTIF(profile_state='provisional') AS still_provisional
FROM `__DEST__.authorship_assignments`
WHERE work_id='https://openalex.org/W4210583209' AND author_offset=1
