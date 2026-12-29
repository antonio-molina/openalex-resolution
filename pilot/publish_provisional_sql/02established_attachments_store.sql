SELECT d.*,s.y,raw.authorships.list[SAFE_OFFSET(d.k)].element.raw_author_name AS raw_name
FROM `__ESTABLISHED__` d JOIN `__SCOPE__` s USING(w,ts)
JOIN `__RAW__` raw ON raw.id=CONCAT('https://openalex.org/W',CAST(d.w AS STRING)) AND raw.updated_date=d.ts
