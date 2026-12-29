SELECT previous_ref,profile_ref,evidence_json FROM `__BASE__.profile_redirects`
UNION ALL
SELECT previous_ref,profile_ref,TO_JSON_STRING(STRUCT(reason_code,'provisional_corpus_v1' AS review_policy)) AS evidence_json
FROM `__DEST__.provisional_redirects`
