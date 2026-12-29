SELECT COUNT(*) AS corrections,
 COUNTIF(c.work_id IS NULL OR p.work_id IS NULL OR c.raw_orcid IS DISTINCT FROM p.raw_orcid
   OR c.effective_orcid IS DISTINCT FROM p.effective_orcid OR c.reported_orcid IS DISTINCT FROM p.reported_orcid
   OR c.proof_json IS DISTINCT FROM p.proof_json OR c.final_explanation IS DISTINCT FROM p.final_explanation
   OR c.profile_ref=c.owner_profile_ref) AS invalid
FROM `__DEST__.orcid_corrections` c FULL JOIN `__BASE__.orcid_corrections` p USING(work_id,source_updated_at,author_offset)
