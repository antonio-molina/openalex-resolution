SELECT a.* FROM `__BASE__.standalone_authorships` a
WHERE NOT EXISTS(SELECT 1 FROM `__DEST__.attachment_delta` d WHERE CONCAT('https://openalex.org/W',d.w)=a.work_id
 AND d.ts=a.source_updated_at AND d.k=a.author_offset AND d.previous_ref=a.profile_ref)
