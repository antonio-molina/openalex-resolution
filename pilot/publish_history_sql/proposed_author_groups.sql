WITH grouped_positions AS (
 SELECT w.work_id,code,UPPER(SUBSTR(w.group_refs_hex,64*idx+1,64)) AS provisional_identity_ref
 FROM `singular-ally-404614.openalex_resolution_sept26_2014_2024_v1.work_versions` w
 CROSS JOIN UNNEST(SPLIT(REGEXP_REPLACE(w.dispositions,r'[^PWX]',''),'')) code WITH OFFSET idx
 WHERE code IN ('P','W','X')
)
SELECT provisional_identity_ref,
 CASE code WHEN 'W' THEN 'matched_2025_orcid_name' WHEN 'X' THEN 'matched_2026_orcid_name'
 ELSE 'proposed_orcid_name' END AS disposition,
 COUNT(*) AS authorship_count,COUNT(DISTINCT work_id) AS work_count
FROM grouped_positions GROUP BY provisional_identity_ref,disposition
