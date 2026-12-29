CREATE TEMP TABLE ef_review_names AS
SELECT p.w,p.k,p.ts,
 r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name,
 r.authorships.list[SAFE_OFFSET(p.k)].element.raw_orcid AS raw_orcid
FROM (SELECT DISTINCT w,k,ts FROM ef_report_keys) p JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
