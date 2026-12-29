SELECT d.*,r.authors[SAFE_OFFSET(d.k)].name AS raw_name,r.authors[SAFE_OFFSET(d.k)].seed AS raw_seed
FROM `__DRAFT__` d LEFT JOIN `__RAW_CORE__` r USING(w)
