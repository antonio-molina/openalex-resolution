SELECT a.* REPLACE(COALESCE(r.new_ref,a.profile_ref) AS profile_ref)
FROM `__BASE__.established_attachments` a
LEFT JOIN `__DEST__.merge_redirects` r ON a.profile_ref=r.old_ref
