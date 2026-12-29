SELECT p.*,h.title,h.publication_date FROM corrected_review_positions p JOIN corrected_review_headers h USING(w,ts)
ORDER BY profile_ref,y DESC,w DESC,k
