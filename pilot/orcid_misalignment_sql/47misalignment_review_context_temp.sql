CREATE TEMP TABLE misalignment_review_context AS
WITH works AS (
 SELECT DISTINCT p.w,p.ts FROM misalignment_positions p WHERE p.coauthor_candidate
)
SELECT CAST(w.w AS STRING) AS work_number,CAST(w.ts AS STRING) AS ts,r.display_name AS title,
 CAST(r.publication_date AS STRING) AS publication_date,TO_JSON_STRING(a.affiliations) AS affiliations_json
FROM works w JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(w.w AS STRING)) AND r.updated_date=w.ts
LEFT JOIN `__AFFILIATIONS__` a ON a.w=w.w
