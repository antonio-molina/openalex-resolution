WITH affected AS (
 SELECT DISTINCT profile_ref FROM `__DEST__.profile_route_delta`
)
SELECT p.w,p.k,p.ts,p.profile_ref,p.profile_state,p.account,p.held,
 r.publication_year AS y,r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name
FROM `__EXPECTED__` p JOIN affected a USING(profile_ref)
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
