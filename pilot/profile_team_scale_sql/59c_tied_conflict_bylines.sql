SELECT p.w,p.k,p.ts,p.profile_ref,p.account,paper.doi,
 ARRAY(SELECT AS STRUCT off AS k,x.element.raw_author_name AS name,x.element.raw_orcid AS orcid
 FROM UNNEST(paper.authorships.list) x WITH OFFSET off ORDER BY off) AS authors
FROM ct_tie_conflict_positions p JOIN `__RAW__` paper
 ON paper.id=CONCAT('https://openalex.org/W',p.w) AND paper.updated_date=p.ts
