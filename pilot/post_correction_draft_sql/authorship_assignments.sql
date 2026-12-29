SELECT a.* REPLACE(
 COALESCE(r.survivor,a.profile_ref) AS profile_ref,
 IF(r.previous_ref IS NOT NULL OR h.profile_ref IS NOT NULL,'grouped',a.profile_state) AS profile_state,
 CASE WHEN r.previous_ref IS NOT NULL THEN r.rule
      WHEN h.profile_ref IS NOT NULL THEN 'release_after_effective_orcid_recheck' ELSE a.reason_code END AS reason_code,
 CASE WHEN r.previous_ref IS NOT NULL THEN TO_JSON(STRUCT(
   a.evidence AS prior_assignment_evidence,
   STRUCT(r.previous_ref AS previous_profile_ref,r.survivor AS surviving_profile_ref,r.rule,
          PARSE_JSON(r.proof_json) AS direct_comparison,r.left_version,r.right_version) AS resolution))
  WHEN h.profile_ref IS NOT NULL THEN TO_JSON(STRUCT(a.evidence AS prior_assignment_evidence,
      STRUCT(h.removed_positions AS excluded_misaligned_positions,h.name_verdict AS remaining_name_verdict) AS hold_review))
  ELSE a.evidence END AS evidence,
 CASE WHEN r.rule='same_effective_orcid' THEN CONCAT(
  'This byline belongs to ',r.survivor_name,'''’s profile. The merged profiles report the same valid ORCID after applying the published corrections, and their full names are compatible.''')
 WHEN r.rule='same_seed_affiliation_or_coauthor' THEN CONCAT(
  'This byline belongs to ',r.survivor_name,'''’s profile. Supporting works share an OpenAlex author ID, have compatible names, and ''',
  IF(STARTS_WITH(JSON_VALUE(r.proof_json,'$.kind'),'shared_'),'share a distinctive coauthor.','share a matching affiliation.'))
 WHEN h.profile_ref IS NOT NULL THEN 'The hold was cleared after excluding the confirmed misaligned ORCID positions. The remaining names are compatible and the byline stays on its existing profile.'
 ELSE a.explanation END AS explanation)
FROM `__BASE__.authorship_assignments` a
LEFT JOIN __ROUTES__ r ON r.previous_ref=a.profile_ref
LEFT JOIN __HOLD_RELEASES__ h ON h.profile_ref=a.profile_ref AND h.reason_code=a.reason_code AND a.profile_state='grouped_on_hold'
