SELECT n.*,a.affiliations,p.title,p.doi FROM ct_review_names n
JOIN ct_review_papers p USING(w,ts) JOIN ct_review_affiliations a USING(w,k,ts)
ORDER BY profile_ref,published DESC,w
