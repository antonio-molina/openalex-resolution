SELECT TO_JSON_STRING((SELECT AS STRUCT n.*,a.affiliations,h.title,h.published,h.doi)) AS payload
FROM lm_review_names n JOIN lm_review_aff a USING(w,k,ts,ref) JOIN lm_review_works h USING(w,ts)
