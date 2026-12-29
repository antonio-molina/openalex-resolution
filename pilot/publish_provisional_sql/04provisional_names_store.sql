SELECT a.anchor.w AS w,a.anchor.k AS k,a.anchor.ts AS ts,
       raw.authorships.list[SAFE_OFFSET(a.anchor.k)].element.raw_author_name AS raw_name
FROM `__DEST__.provisional_index` a JOIN `__RAW__` raw
  ON raw.id=CONCAT('https://openalex.org/W',CAST(a.anchor.w AS STRING)) AND raw.updated_date=a.anchor.ts
