SELECT profile_ref,ANY_VALUE(orcid) AS orcid,ANY_VALUE(canonical_name) AS canonical_name,LOGICAL_OR(is_new) AS is_new,
       MIN(publication_year) AS oldest_added_year,MAX(publication_year) AS newest_added_year,COUNT(*) AS added
FROM update_delta_rows GROUP BY profile_ref
ORDER BY added DESC,profile_ref LIMIT 20
