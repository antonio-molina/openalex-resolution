CREATE TEMP TABLE ct_review_names AS
SELECT p.*,
 r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name,
 r.authorships.list[SAFE_OFFSET(p.k)].element.raw_orcid AS raw_orcid
FROM ct_review_positions p JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
