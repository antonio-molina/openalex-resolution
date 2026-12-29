WITH affected AS (
 SELECT DISTINCT profile_ref FROM `__DEST__.profile_route_delta`
)
SELECT p.w,p.k,p.ts,p.ref AS profile_ref,p.state AS profile_state,p.account,p.held,
 r.publication_year AS y,r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name
FROM `__EXPECTED__` p JOIN affected a ON p.ref=a.profile_ref
JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
