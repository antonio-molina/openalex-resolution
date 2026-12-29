SELECT p.w,p.k,p.ts,p.profile_ref,p.profile_state,p.account,p.held,
 r.publication_year AS y,r.authorships.list[SAFE_OFFSET(p.k)].element.raw_author_name AS raw_name
FROM `__MEMBERSHIP_KEYS__` p JOIN `__RAW__` r
 ON r.id=CONCAT('https://openalex.org/W',p.w) AND r.updated_date=p.ts
