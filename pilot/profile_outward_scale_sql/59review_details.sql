SELECT TO_JSON_STRING((SELECT AS STRUCT n.*,a.affiliations,h.title,h.published,h.doi)) AS payload
FROM os_review_names n JOIN os_review_aff a USING(w,k,ts,ref) JOIN os_review_works h USING(w,ts)
