SELECT TO_JSON_STRING((SELECT AS STRUCT p.*,n.raw_name,n.raw_orcid,r.affiliations,
 h.title,h.year,h.published,h.topic,h.subfield,h.retracted)) AS payload
FROM likely_members p JOIN likely_raw r USING(w,k,ts) JOIN likely_names n USING(w,k,ts) JOIN likely_works h USING(w,ts)
