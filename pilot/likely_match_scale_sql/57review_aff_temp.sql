CREATE TEMP TABLE lm_review_aff AS
SELECT p.w,p.k,p.ts,p.ref,
 ARRAY(SELECT REGEXP_REPLACE(x.element,r'[\w.+-]+@[\w.-]+','[email redacted]')
   FROM UNNEST(r.authorships.list[SAFE_OFFSET(p.k)].element.raw_affiliation_strings.list) x WHERE x.element IS NOT NULL) AS affiliations
FROM lm_review_keys p JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
