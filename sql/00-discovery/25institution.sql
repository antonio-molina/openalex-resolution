WITH sample AS (
 SELECT work_id,author_index,raw_affiliations[OFFSET(0)] raw_text,institution_ids[OFFSET(0)] institution_id
 FROM authorships_2026
 WHERE ARRAY_LENGTH(raw_affiliations)=1 AND ARRAY_LENGTH(institution_ids)=1
 ORDER BY FARM_FINGERPRINT(work_id), author_index LIMIT 1000
), catalog AS (
 SELECT id, ANY_VALUE(display_name) display_name FROM `singular-ally-404614.openalex_sept26.institutions_raw`
 GROUP BY id HAVING COUNT(*)=1
)
SELECT work_id,author_index,raw_text,institution_id,display_name
FROM sample LEFT JOIN catalog ON institution_id=id
WHERE display_name IS NULL OR STRPOS(NORMALIZE_AND_CASEFOLD(raw_text,NFKC),NORMALIZE_AND_CASEFOLD(display_name,NFKC))=0
ORDER BY work_id,author_index LIMIT 30
