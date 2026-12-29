SELECT work_num,source_updated_at,author_offset,publication_year,doi,orcid,raw_name,canonical_name,profile_ref,reason_code
FROM update_delta_rows
QUALIFY ROW_NUMBER() OVER (PARTITION BY reason_code ORDER BY FARM_FINGERPRINT(CONCAT('orcid-update-review:',CAST(work_num AS STRING),':',CAST(author_offset AS STRING))))<=6
ORDER BY reason_code,publication_year DESC,work_num
