SELECT (SELECT COUNT(*) FROM `__DEST__.merge_membership` WHERE survivor='__KAN_WINNER__') AS in_merged_profile,
 (SELECT COUNT(*) FROM `__DEST__.merge_membership` WHERE survivor='__KAN_WINNER__' AND member IN (__KAN_MEMBERS__)) AS exact_members,
 (SELECT COUNT(*) FROM `__DEST__.group_profiles` WHERE profile_ref='__KAN_SIXTH__') AS separate_active,
 (SELECT COUNT(*) FROM `__DEST__.profile_redirects` WHERE previous_ref='__KAN_SIXTH__') AS sixth_redirects,
 (SELECT COUNT(*) FROM `__DEST__.authorship_assignments`
  WHERE work_id='https://openalex.org/W7203970974' AND author_offset=5 AND profile_state='provisional'
   AND profile_ref='__KAN_INCOMING__') AS incoming_preserved
