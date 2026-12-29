CREATE TEMP TABLE bp_study_signals AS
SELECT p.profile_ref,COUNT(*) AS bylines,
 LOGICAL_OR(p.account IS NOT NULL) AS account,
 LOGICAL_OR(IFNULL(ARRAY_LENGTH(f.institutions)>0,FALSE)) AS affiliation,
 LOGICAL_OR(IFNULL(ARRAY_LENGTH(f.coauthors)>0,FALSE)) AS collaborator,
 LOGICAL_OR(IFNULL(f.seed>0,FALSE)) AS openalex_id,
 LOGICAL_OR(IFNULL(ARRAY_LENGTH(REGEXP_EXTRACT_ALL(p.block,r'[\p{L}]{2,}'))>=2,FALSE)) AS two_name_tokens
FROM `__FINAL10__` p LEFT JOIN `__FEATURES__` f USING(w,k,ts)
WHERE p.state='provisional' GROUP BY p.profile_ref
