SELECT p.* FROM `__BASE__.provisional_names` p
WHERE NOT EXISTS(SELECT 1 FROM `__DEST__.attachment_delta` d WHERE d.w=p.w AND d.k=p.k AND d.ts=p.ts)
