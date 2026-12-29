SELECT p.w,p.k,p.ts,n.raw_name
FROM ta_normalized_review_keys p JOIN `__PROVISIONAL_NAMES__` n USING(w,k,ts)
