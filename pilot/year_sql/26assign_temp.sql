CREATE TEMP TABLE assignments AS
SELECT u.id,u.ts,u.k,u.seed,
 CASE WHEN g.compact IS NOT NULL THEN g.status
 WHEN c.status='eligible_account' THEN 'unresolved_single_account'
 WHEN c.status IS NOT NULL THEN c.status
 WHEN u.block IS NULL THEN 'unresolved_missing_name'
 WHEN NULLIF(TRIM(u.raw_orcid),'') IS NOT NULL THEN 'hold_invalid_orcid'
 ELSE 'unresolved_no_orcid' END status,
 g.compact proposed_account,
 COALESCE(g.published_ref,TO_HEX(SHA256(IF(g.compact IS NOT NULL,
   TO_JSON_STRING(STRUCT('orcid-name-v2' AS policy,g.compact,g.block)),
   TO_JSON_STRING(STRUCT('occurrence-v2' AS policy,u.id,u.ts,u.k)))))) proposal
FROM universe u
LEFT JOIN classified_account c USING(id,ts,k)
LEFT JOIN eligible_groups g ON c.compact=g.compact AND c.status='eligible_account'
