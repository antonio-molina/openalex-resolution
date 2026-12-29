SELECT a.* REPLACE(
 IF(d.w IS NULL,a.profile_ref,UPPER(TO_HEX(d.profile_ref))) AS profile_ref,
 IF(d.w IS NULL,a.profile_state,'grouped') AS profile_state,
 IF(d.w IS NULL,a.reason_code,'same_openalex_id_name_affiliation_or_distinctive_coauthor') AS reason_code,
 IF(d.w IS NULL,a.evidence,TO_JSON(STRUCT(
   r.seed AS openalex_author_number,r.op AS compatible_name_operation,
   NULLIF(r.aff,'') AS affiliation_evidence,NULLIF(r.team,'') AS coauthor_evidence,r.coauthor,
   r.aff_left AS left_affiliation_offset,r.aff_right AS right_affiliation_offset,
   STRUCT(CONCAT('https://openalex.org/W',r.lw) AS work_id,l.source_updated_at AS source_updated_at,r.lk AS author_offset) AS left_witness,
   STRUCT(CONCAT('https://openalex.org/W',r.rw) AS work_id,q.source_updated_at AS source_updated_at,r.rk AS author_offset) AS right_witness,
   a.profile_ref AS previous_profile_ref))) AS evidence,
 IF(d.w IS NULL,a.explanation,CONCAT(
   'This provisional profile joined an established profile. The supporting bylines share an OpenAlex author ID, have compatible names, and ',
   CASE WHEN r.aff!='' AND r.team!='' THEN CONCAT('share a matching affiliation and a distinctive coauthor, ',r.coauthor,'.')
        WHEN r.aff!='' THEN 'share a matching institutional affiliation.'
        ELSE CONCAT('share a distinctive coauthor, ',r.coauthor,'.') END)) AS explanation)
FROM `__BASE__.authorship_assignments` a
LEFT JOIN `__DELTA__` d
 ON a.work_id=CONCAT('https://openalex.org/W',d.w) AND a.source_updated_at=d.ts AND a.author_offset=d.k
 AND a.profile_state='provisional' AND a.profile_ref=CONCAT('scitility-provisional:',TO_HEX(d.previous_ref))
LEFT JOIN `__ROUTES__` r ON r.old_ref=d.previous_ref AND r.seed=d.seed
LEFT JOIN `__BASE__.work_versions` l ON l.work_id=CONCAT('https://openalex.org/W',r.lw)
LEFT JOIN `__BASE__.work_versions` q ON q.work_id=CONCAT('https://openalex.org/W',r.rw)
