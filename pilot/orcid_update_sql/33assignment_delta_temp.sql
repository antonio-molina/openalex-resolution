CREATE TEMP TABLE update_delta AS
SELECT o.w,o.k,o.y,o.ts,o.account,o.block,p.ref,p.canonical_name,p.is_new,
  CASE WHEN o.block=p.normal THEN 'normalized_full_name'
       WHEN ARRAY_TO_STRING(ARRAY(
          SELECT t FROM UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE(o.block,NFD),r'\p{M}',''),r'[\p{L}]+')) t
          ORDER BY t),' ') =
            ARRAY_TO_STRING(ARRAY(
          SELECT t FROM UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE(p.normal,NFD),r'\p{M}',''),r'[\p{L}]+')) t
          ORDER BY t),' ')
        THEN 'same_normalized_name_tokens'
       ELSE 'initials_or_omitted_tokens' END AS name_operation,
  CASE WHEN e.w IS NOT NULL THEN 'existing_exact_orcid_name'
       WHEN p.is_new AND o.block=p.normal THEN 'new_orcid_exact_name'
       WHEN p.is_new THEN 'new_orcid_compatible_name'
       ELSE 'existing_orcid_compatible_name' END AS reason
FROM update_occurrences o JOIN update_profiles p USING(account)
LEFT JOIN prior_exact_recheck e ON e.w=o.w AND e.k=o.k AND e.account=o.account
WHERE o.status='eligible_occurrence'
 AND (p.is_new OR e.w IS NOT NULL OR o.block IS DISTINCT FROM p.normal)
