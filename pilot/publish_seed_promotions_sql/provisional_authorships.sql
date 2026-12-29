SELECT a.* FROM `__BASE__.provisional_authorships` a
WHERE NOT EXISTS (SELECT 1 FROM `__DEST__.assignment_delta` d
 WHERE a.work_id=CONCAT('https://openalex.org/W',d.w)
   AND a.source_updated_at=d.ts AND a.author_offset=d.k
   AND a.profile_ref=CONCAT('scitility-provisional:',TO_HEX(d.previous_ref)))
