SELECT TO_JSON_STRING(STRUCT(p.w,p.k,p.ts,p.ref,r.title,r.published,r.doi,n.raw_name,n.raw_orcid,
 n.raw_author_count,n.neighbors,n.raw_name_occurrences,a.affiliations)) AS payload
FROM ef_report_keys p JOIN ef_review_works r USING(w,ts)
JOIN ef_review_names n USING(w,k,ts) JOIN ef_review_aff a USING(w,k,ts)
