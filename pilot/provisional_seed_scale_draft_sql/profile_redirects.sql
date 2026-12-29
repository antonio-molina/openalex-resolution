SELECT p.previous_ref,COALESCE(u.profile_ref,p.profile_ref) AS profile_ref,p.evidence_json
FROM `__BASE__.profile_redirects` p LEFT JOIN `__ALIASES__` u USING(previous_ref)
UNION ALL
SELECT CONCAT('scitility-provisional:',TO_HEX(r.old_ref)),UPPER(TO_HEX(r.profile_ref)),
 TO_JSON_STRING(STRUCT(r.seed AS openalex_author_number,r.op AS compatible_name_operation,
                       NULLIF(r.aff,'') AS affiliation_evidence,NULLIF(r.team,'') AS coauthor_evidence))
FROM `__ROUTES__` r
