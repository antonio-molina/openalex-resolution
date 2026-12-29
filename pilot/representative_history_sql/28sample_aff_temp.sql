CREATE TEMP TABLE sampled_affiliations AS
SELECT k.w,k.k,ARRAY_AGG(DISTINCT x.element IGNORE NULLS ORDER BY x.element) AS raw_affiliations
FROM rule_needed k JOIN `singular-ally-404614.openalex_sept26.works_raw` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(k.w AS STRING)) AND r.updated_date=k.ts
CROSS JOIN UNNEST(r.authorships.list) a WITH OFFSET off
CROSS JOIN UNNEST(a.element.raw_affiliation_strings.list) x
WHERE k.k=off GROUP BY 1,2
