SELECT s.profile_ref,s.before_count AS previous_authorships,s.n AS remaining_authorships,s.moved_out,
 IF(s.n=0,'emptied_by_individual_attachments','retained_provisional_membership') AS disposition
FROM `__DEST__.affected_profile_stats` s
WHERE s.before_state='provisional' AND s.moved_out>0
