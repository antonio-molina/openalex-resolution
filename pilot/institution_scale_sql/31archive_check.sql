SELECT COUNT(*) AS works,COUNT(DISTINCT work_num) AS distinct_works,SUM(authorships) AS authorships,
 SUM(BYTE_LENGTH(affiliations)) AS original_payload_bytes,COUNTIF(affiliations='') AS no_explicit_claim_works,
 SUM(IF(affiliations='',0,1+LENGTH(affiliations)-LENGTH(REPLACE(affiliations,CHR(59),'')))) AS explicit_claims
FROM institution_review
